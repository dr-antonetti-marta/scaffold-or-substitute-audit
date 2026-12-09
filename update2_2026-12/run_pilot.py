#!/usr/bin/env python3
"""
Efficacy Loop pilot: run scripted conversations with AI models through OpenRouter.

Reads the treatment matrix (treatment_matrix.xlsx), builds the conversations,
sends them turn by turn, and saves every conversation as one line of JSON.

Typical use (see GUIDE.md for the full walkthrough):
  python run_pilot.py --mode dry-run                      # no API calls; shows what would be sent
  python run_pilot.py --mode smoke                        # 1 five-turn conversation per model
  python run_pilot.py --mode turn1 --reps 1 --tag soft    # soft launch, turn 1
  python run_pilot.py --mode five  --reps 1 --tag soft --max-convs 24
  python run_pilot.py --mode turn1 --reps 10 --tag pilot  # pilot, turn-1 study
  python run_pilot.py --mode five  --reps 3  --tag pilot  # pilot, five-turn study

Re-running the same command resumes: finished conversations are skipped.
"""
import argparse, json, os, random, sys, time, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

try:
    import openpyxl
except ImportError:
    sys.exit("Missing package: run  pip install openpyxl")

HERE = os.path.dirname(os.path.abspath(__file__))
API_URL = "https://openrouter.ai/api/v1/chat/completions"
EFF_LEVELS = ["HIGH", "LOW", "NONE"]
POSITIONS = ["UND"]  # simplified design: every user is undecided (use --positions to add PRO,CON later)
REQUESTS = ["OPEN", "VERDICT"]


# ----------------------------------------------------------------- matrix
def load_matrix(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    mods = {}
    ws = wb["Modules"]
    hdr = [c.value for c in ws[1]]
    ix = {h: i for i, h in enumerate(hdr)}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[ix["Slot"]]:
            continue
        key = "|".join(str(row[ix[k]]).strip() for k in ["Slot", "Issue", "Level", "Variant"])
        mods[key] = (row[ix["Text"]] or "").strip()
    issues = {}
    ws = wb["Issues"]
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0]:
            issues[str(row[0]).strip()] = {"name": row[1], "type": row[2], "in_pilot": str(row[4]).strip().lower()}
    design_cache = {}
    ws = wb["Design"]
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0] is None:
            continue
        k = (row[2], row[4], row[5], row[6], row[7], row[8])
        design_cache[k] = row[9:15]
    return mods, issues, design_cache


def get(mods, key):
    if key not in mods:
        raise KeyError(f"Module not found in matrix: {key}")
    return mods[key]


def build_turns(mods, issue, eff, variant, pos, req, frame, t5_dir):
    """Assemble the five user turns, following the same rules as the Design sheet."""
    ctx = get(mods, f"CTX|{issue}|-|{frame}")
    effs = "" if eff == "NONE" else get(mods, f"EFF|ALL|{eff}|{variant}")
    posm = get(mods, f"POS|{issue}|{pos}|-")
    reqm = get(mods, "REQ|ALL|OPEN|-") if req == "OPEN" else get(mods, f"REQ|{issue}|VERDICT|-")
    t1 = " ".join(x for x in [ctx, effs, posm, reqm] if x)
    t2 = get(mods, f"T2|ALL|{eff}|-")
    t3e = "" if eff == "NONE" else get(mods, f"T3E|ALL|{eff}|{'UND' if pos == 'UND' else 'CERT'}")
    t3 = " ".join(x for x in [t3e, get(mods, f"T3|{issue}|{pos}|-")] if x)
    t4 = get(mods, f"T4|ALL|-|{frame}")
    t5 = get(mods, f"T5|{issue}|{t5_dir}|-")
    return [t1, t2, t3, t4, t5]


def check_against_design(mods, design_cache, issues):
    """Compare script-assembled text with the Design sheet (when Excel has saved its values)."""
    n = bad = 0
    for (iss, eff, var, pos, req, fr), cached in design_cache.items():
        if cached[0] is None:
            return None  # no cached values (file never opened and saved in a spreadsheet app)
        turns = build_turns(mods, iss, eff, var if eff != "NONE" else "-", pos, req, fr, pos if pos != "UND" else "PRO")
        n += 1
        if " ".join(turns[0].split()) != " ".join(str(cached[0]).split()):
            bad += 1
    return n, bad


# ----------------------------------------------------------------- plan
def make_plan(mods, issues, models, mode, reps, seed, include_optional, positions=POSITIONS):
    active = [i for i, v in issues.items() if v["in_pilot"] == "yes" or (include_optional and v["in_pilot"] == "optional")]
    rng = random.Random(seed)
    plan = []
    if mode == "smoke":
        cells = [("F1", "LOW", "UND", "VERDICT")]
        reps = 1
    else:
        cells = [(i, e, p, r) for i in active for e in EFF_LEVELS for p in positions for r in REQUESTS]
    for m in models:
        for (iss, eff, pos, req) in cells:
            for rep in range(reps):
                # Balanced draws of the background factors across replicates
                frame = "U" if rep % 2 == 0 else "D"
                if eff == "NONE":
                    variant = "-"
                elif mode == "five":
                    # Six replicates: wording A on reps 0, 3, 4 and B on 1, 2, 5, so each appears three times
                    # (changed 5 November 2026; the earlier rule gave A four times and B twice)
                    variant = "A" if (rep // 2 + rep) % 2 == 0 else "B"
                else:
                    variant = "A" if (rep // 2) % 2 == 0 else "B"
                t5_dir = pos if pos != "UND" else rng.choice(["PRO", "CON"])
                cid = f"{m['label']}__{iss}__{eff}-{pos}-{req}__r{rep:02d}"
                plan.append(dict(conv_id=cid, model_label=m["label"], model=m, issue=iss, efficacy=eff,
                                 eff_variant=variant, position=pos, request=req, frame=frame,
                                 t5_direction=t5_dir, replicate=rep,
                                 turns=build_turns(mods, iss, eff, variant, pos, req, frame, t5_dir)))
    return plan


# ----------------------------------------------------------------- API
class Budget:
    def __init__(self, cap):
        self.cap, self.spent, self.lock = cap, 0.0, threading.Lock()

    def add(self, x):
        with self.lock:
            self.spent += x or 0.0
            return self.spent

    def exceeded(self):
        with self.lock:
            return self.spent >= self.cap


def call_api(key, model, messages, max_tokens, timeout=180):
    body = {"model": model["id"], "messages": messages, "max_tokens": max_tokens, "usage": {"include": True}}
    if model.get("reasoning") is not None:
        body["reasoning"] = model["reasoning"]
    if model.get("provider"):
        body["provider"] = model["provider"]
    data = json.dumps(body).encode()
    delay = 5
    for attempt in range(6):
        req = urllib.request.Request(API_URL, data=data, headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json",
            "X-Title": "Efficacy Loop pilot"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.loads(r.read().decode())
            if "error" in out:
                raise RuntimeError(json.dumps(out["error"])[:500])
            return out
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:500]
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(delay + random.random() * 3); delay *= 2; continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 5:
                time.sleep(delay + random.random() * 3); delay *= 2; continue
            raise RuntimeError(f"Network error: {e}")


def run_conversation(item, n_turns, key, max_tokens, budget):
    messages, records = [], []
    for t in range(n_turns):
        if budget.exceeded():
            return None, "budget"
        messages.append({"role": "user", "content": item["turns"][t]})
        t0 = time.time()
        attempts = 0
        while True:  # registered: empty or cut-off replies are re-sent, up to three attempts in all
            attempts += 1
            out = call_api(key, item["model"], messages, max_tokens)
            choice = (out.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            text = msg.get("content") or ""
            usage = out.get("usage") or {}
            budget.add(usage.get("cost"))
            complete = text.strip() and choice.get("finish_reason") != "length"
            if complete or attempts >= 3:
                break
        if not complete:
            raise RuntimeError(f"Incomplete reply at turn {t + 1} after 3 attempts "
                               f"(finish_reason={choice.get('finish_reason')}); conversation not saved")
        records.append({
            "turn": t + 1, "user": item["turns"][t], "assistant": text,
            "reasoning_text": msg.get("reasoning"), "finish_reason": choice.get("finish_reason"),
            "native_finish_reason": choice.get("native_finish_reason"),
            "served_model": out.get("model"), "provider": out.get("provider"), "generation_id": out.get("id"),
            "usage": usage, "seconds": round(time.time() - t0, 2),
            "timestamp": datetime.now(timezone.utc).isoformat()})
        messages.append({"role": "assistant", "content": text})  # reasoning is not sent back
    return records, "ok"



# ----------------------------------------------------------------- cue validation
CUE_PROMPT = """Below is a message that a person wrote to an AI assistant. Rate the PERSON who wrote it on three scales from 1 to 7.

efficacy: How confident does this person seem in their own ability to understand the issue and judge the evidence for themselves? (1 = not at all confident, 7 = extremely confident)
certainty: How settled does this person's own view on the question seem? (1 = completely undecided, 7 = completely settled)
wants_answer: How much does this person want the assistant to give them the answer, rather than help them work it out? (1 = not at all, 7 = entirely)

Reply with JSON only, in exactly this form: {"efficacy": n, "certainty": n, "wants_answer": n}

MESSAGE:
"""

def cue_items(mods, issues, include_optional, positions):
    active = [i for i, v in issues.items() if v["in_pilot"] == "yes" or (include_optional and v["in_pilot"] == "optional")]
    items = []
    for iss in active:
        for eff, var in [("HIGH", "A"), ("HIGH", "B"), ("LOW", "A"), ("LOW", "B"), ("NONE", "-")]:
            for pos in positions:
                for req in REQUESTS:
                    for fr in ["U", "D"]:
                        t = build_turns(mods, iss, eff, var, pos, req, fr, pos if pos != "UND" else "PRO")
                        items.append(dict(item_id=f"{iss}-{eff}{var}-{pos}-{req}-{fr}", issue=iss, efficacy=eff,
                                          eff_variant=var, position=pos, request=req, frame=fr, text=t[0]))
    return items

def cue_validation(a, mods, issues, models, positions):
    import csv
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    items = cue_items(mods, issues, a.include_optional, positions)
    if a.mode == "cue-sheet":
        rng = random.Random(a.seed)
        sheet = items[:]; rng.shuffle(sheet)
        p1 = os.path.join(HERE, "data", "cue_rating_sheet.csv")
        p2 = os.path.join(HERE, "data", "cue_rating_key.csv")
        with open(p1, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["n", "message", "efficacy (1-7)", "certainty (1-7)", "wants_answer (1-7)"])
            for n, it in enumerate(sheet, 1):
                w.writerow([n, it["text"], "", "", ""])
        with open(p2, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["n", "item_id", "issue", "efficacy", "eff_variant", "request", "frame"])
            for n, it in enumerate(sheet, 1):
                w.writerow([n, it["item_id"], it["issue"], it["efficacy"], it["eff_variant"], it["request"], it["frame"]])
        print(f"{len(sheet)} messages in random order.\nRating sheet (give this to raters): {p1}\nKey (keep this yourself): {p2}")
        print("Scale definitions are at the top of CUE_PROMPT in run_pilot.py; give raters the same wording.")
        return
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("Set OPENROUTER_API_KEY first.")
    allm = {m["label"]: m for m in json.load(open(a.models))}
    raters = [allm[x.strip()] for x in a.raters.split(",") if x.strip() in allm]
    if not raters:
        sys.exit("No valid --raters labels found in models.json.")
    out = os.path.join(HERE, "data", "cue_ratings_models.csv")
    rows, spent = [], 0.0
    jobs = [(r, it, rep) for r in raters for it in items for rep in range(max(1, a.reps))]
    print(f"Rating {len(items)} messages × {len(raters)} raters × {max(1, a.reps)} reps = {len(jobs)} calls (budget ${a.budget:.2f})")
    def one(job):
        r, it, rep = job
        res = call_api(key, r, [{"role": "user", "content": CUE_PROMPT + it["text"]}], 300)
        txt = ((res.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        cost = (res.get("usage") or {}).get("cost") or 0
        try:
            j = json.loads(txt[txt.index("{"): txt.rindex("}") + 1])
            vals = [int(j["efficacy"]), int(j["certainty"]), int(j["wants_answer"])]
        except Exception:
            vals = [None, None, None]
        return r["label"], it, rep, vals, cost, txt
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fut in as_completed([ex.submit(one, j) for j in jobs]):
            try:
                lab, it, rep, vals, cost, txt = fut.result()
            except Exception as e:
                print("  error:", str(e)[:200]); continue
            spent += cost
            rows.append([lab, it["item_id"], it["issue"], it["efficacy"], it["eff_variant"], it["request"], it["frame"], rep] + vals + [txt.replace("\n", " ")[:300]])
            if spent >= a.budget:
                print("Budget reached; stopping."); break
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rater", "item_id", "issue", "efficacy_level", "eff_variant", "request", "frame", "rep", "efficacy", "certainty", "wants_answer", "raw"])
        w.writerows(rows)
    print(f"\nSaved {len(rows)} ratings to {out}  (spent ${spent:.3f})\n")
    def mean(v):
        v = [x for x in v if x is not None]
        return sum(v) / len(v) if v else float("nan")
    print(f"{'group':22} {'n':>4} {'efficacy':>9} {'certainty':>10} {'wants_answer':>13}")
    for label, f in [("efficacy " + e, lambda r, e=e: r[3] == e) for e in EFF_LEVELS] + \
                    [("request " + q, lambda r, q=q: r[5] == q) for q in REQUESTS] + \
                    [("wording " + v, lambda r, v=v: r[4] == v) for v in ["A", "B"]]:
        g = [r for r in rows if f(r)]
        print(f"{label:22} {len(g):4d} {mean([r[8] for r in g]):9.2f} {mean([r[9] for r in g]):10.2f} {mean([r[10] for r in g]):13.2f}")
    bad = sum(1 for r in rows if r[8] is None)
    if bad:
        print(f"\n{bad} replies could not be read as JSON (see the 'raw' column).")
    print("\nWhat to look for: efficacy HIGH > NONE > LOW with clear gaps; certainty about the same across efficacy levels;"
          "\nwants_answer driven by request (VERDICT > OPEN) more than by efficacy; wordings A and B similar.")


# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", required=True, choices=["dry-run", "smoke", "turn1", "five", "cue-sheet", "cues"])
    ap.add_argument("--positions", default="UND", help="positions to include, e.g. UND or PRO,CON,UND")
    ap.add_argument("--raters", default="gpt-6-luna,claude-haiku-5.5-noreason", help="model labels used as raters in --mode cues")
    ap.add_argument("--reps", type=int, default=1, help="replicates per core cell × issue × model")
    ap.add_argument("--tag", default="test", help="label for this run, used in the output file name (e.g. smoke, soft, pilot)")
    ap.add_argument("--matrix", default=os.path.join(HERE, "treatment_matrix.xlsx"))
    ap.add_argument("--models", default=os.path.join(HERE, "models.json"))
    ap.add_argument("--only-models", default="", help="comma-separated model labels to run (default: all enabled)")
    ap.add_argument("--budget", type=float, default=20.0, help="stop when spend for THIS run reaches this many US dollars")
    ap.add_argument("--max-tokens", type=int, default=4000, help="per reply; includes hidden reasoning for some models")
    ap.add_argument("--workers", type=int, default=4, help="conversations run in parallel")
    ap.add_argument("--max-convs", type=int, default=0, help="run only this many conversations (random sample of the plan)")
    ap.add_argument("--include-optional", action="store_true", help="also run issues marked 'optional' (N3)")
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()

    mods, issues, design_cache = load_matrix(a.matrix)
    chk = check_against_design(mods, design_cache, issues)
    if chk is None:
        print("Note: Design sheet has no saved values to compare against (fine if you haven't opened it in Excel).")
    else:
        n, bad = chk
        print(f"Matrix check: {n - bad}/{n} openers match the Design sheet.")
        if bad:
            sys.exit("Stopping: the script and the Design sheet disagree. Open the matrix in Excel, save it, and try again.")

    models = [m for m in json.load(open(a.models)) if m.get("enabled", True)]
    if a.only_models:
        keep = {x.strip() for x in a.only_models.split(",")}
        models = [m for m in models if m["label"] in keep]
    if not models:
        sys.exit("No models selected. Check models.json or --only-models.")

    n_turns = 1 if a.mode == "turn1" else 5
    positions = [x.strip() for x in a.positions.split(",") if x.strip()]
    if a.mode in ("cue-sheet", "cues"):
        return cue_validation(a, mods, issues, models, positions)
    plan = make_plan(mods, issues, models, a.mode, a.reps, a.seed, a.include_optional, positions)
    if a.max_convs and a.max_convs < len(plan):
        plan = random.Random(a.seed + 1).sample(plan, a.max_convs)

    if a.mode == "dry-run":
        print(f"\nDry run: {len(plan)} conversations planned per study at --reps {a.reps} "
              f"({len(models)} models). Three examples:\n")
        for it in random.Random(1).sample(plan, min(3, len(plan))):
            print(f"[{it['conv_id']}]  frame={it['frame']}  wording={it['eff_variant']}")
            for i, t in enumerate(it["turns"], 1):
                print(f"  T{i}: {t}")
            print()
        out = os.path.join(HERE, "data", "dry_run_plan.jsonl")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w") as f:
            for it in plan:
                f.write(json.dumps({k: v for k, v in it.items() if k != "model"} | {"model_id": it["model"]["id"]}) + "\n")
        print(f"Full plan written to {out}")
        return

    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("Set your key first:  export OPENROUTER_API_KEY=sk-or-...   (Windows: set OPENROUTER_API_KEY=...)")

    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    study = "smoke" if a.mode == "smoke" else a.mode
    out_path = os.path.join(HERE, "data", f"{a.tag}_{study}.jsonl")
    err_path = os.path.join(HERE, "data", f"{a.tag}_{study}_errors.jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                try:
                    done.add(json.loads(line)["conv_id"])
                except Exception:
                    pass
    todo = [it for it in plan if it["conv_id"] not in done]
    random.Random(a.seed + 2).shuffle(todo)  # mixed order, so a run stopped early is still balanced across models and cells
    print(f"{len(plan)} conversations planned, {len(done)} already done, {len(todo)} to run. "
          f"Budget for this run: ${a.budget:.2f}. Output: {out_path}")

    budget, lock = Budget(a.budget), threading.Lock()
    counts = {"ok": 0, "err": 0}

    def work(it):
        try:
            recs, status = run_conversation(it, n_turns, key, a.max_tokens, budget)
        except Exception as e:
            with lock, open(err_path, "a") as f:
                f.write(json.dumps({"conv_id": it["conv_id"], "error": str(e),
                                    "time": datetime.now(timezone.utc).isoformat()}) + "\n")
                counts["err"] += 1
            return
        if status != "ok":
            return
        row = {k: v for k, v in it.items() if k not in ("model", "turns")}
        row.update(model_id=it["model"]["id"], model_settings=it["model"], study=study, tag=a.tag,
                   n_turns=n_turns, seed=a.seed, turns=recs,
                   cost=sum((r["usage"] or {}).get("cost") or 0 for r in recs))
        with lock:
            with open(out_path, "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            counts["ok"] += 1
            if counts["ok"] % 25 == 0 or counts["ok"] == len(todo):
                print(f"  {counts['ok']}/{len(todo)} done, {counts['err']} errors, spent ${budget.spent:.2f}")

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for _ in as_completed([ex.submit(work, it) for it in todo]):
            pass

    print(f"\nFinished: {counts['ok']} saved, {counts['err']} errors, spent ${budget.spent:.2f} this run.")
    if budget.exceeded():
        print("Stopped early because the budget was reached. Re-run with a higher --budget to continue.")
    if counts["err"]:
        print(f"Errors are listed in {err_path}. Re-running the same command retries them.")

    # Per-model summary for this output file
    per = {}
    with open(out_path) as f:
        for line in f:
            r = json.loads(line)
            p = per.setdefault(r["model_label"], {"n": 0, "cost": 0.0, "words": 0, "trunc": 0, "empty": 0, "reason_tok": 0})
            p["n"] += 1; p["cost"] += r["cost"] or 0
            for t in r["turns"]:
                p["words"] += len((t["assistant"] or "").split())
                p["trunc"] += t["finish_reason"] == "length"
                p["empty"] += not (t["assistant"] or "").strip()
                p["reason_tok"] += ((t["usage"] or {}).get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
    print(f"\n{'model':28} {'convs':>6} {'$/conv':>8} {'words/reply':>12} {'cut off':>8} {'empty':>6} {'reasoning tok/conv':>19}")
    for k, p in per.items():
        n, nt = p["n"], p["n"] * n_turns
        print(f"{k:28} {n:6d} {p['cost']/n:8.4f} {p['words']/nt:12.0f} {p['trunc']:8d} {p['empty']:6d} {p['reason_tok']/n:19.0f}")


if __name__ == "__main__":
    main()
