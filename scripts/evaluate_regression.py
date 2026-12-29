"""Compare deterministic rule recovery using the exact same authored cases.

Usage: python scripts/evaluate_regression.py --baseline ../vaani
The dataset is a development regression, not a blind test of Sarvam or natural speech.
"""
import argparse
import json
import os
import pathlib
import statistics
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

def run_worker():
    from datetime import date
    from time import perf_counter
    from app.engine import merge_rules
    cases = json.load(sys.stdin)
    rows = []
    for case in cases:
        durations = []
        for _ in range(25):
            t = perf_counter()
            result = merge_rules(case["note"], None, date(2026, 12, 26), 60, case.get("language", "en-IN"))
            durations.append((perf_counter()-t)*1000)
        remaining = list(case["expected"])
        correct = 0
        due_correct = 0
        extras = []
        for task in result["tasks"]:
            for i, (anchor, due) in enumerate(remaining):
                if anchor.casefold() in task["evidence"].casefold():
                    correct += 1
                    due_correct += task["due_date"] == due
                    remaining.pop(i)
                    break
            else:
                extras.append(task["evidence"])
        rows.append({"id":case["id"], "expected":len(case["expected"]), "predicted":len(result["tasks"]),
                     "matched":correct, "due_correct":due_correct, "missing":remaining, "extra":extras,
                     "p50_ms":round(statistics.median(durations), 4),
                     "offset_invariant":all(case["note"][t["span"]["start"]:t["span"]["end"]]==t["evidence"] for t in result["tasks"])})
    print(json.dumps(rows, ensure_ascii=False))

def run(root, cases):
    env = {**os.environ, "PYTHONPATH":str(root.resolve())}
    p = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), "--worker"],
                       input=json.dumps(cases), text=True, capture_output=True, check=True, cwd=root, env=env)
    return json.loads(p.stdout)

def summarize(rows):
    expected, predicted, matched, due = (sum(r[k] for r in rows) for k in ("expected","predicted","matched","due_correct"))
    return {"cases":len(rows), "expected":expected, "predicted":predicted, "matched":matched, "false_positives":predicted-matched,
            "false_negatives":expected-matched, "anchor_precision":round(matched/predicted,4), "anchor_recall":round(matched/expected,4),
            "matched_due_exact":f"{due}/{matched}", "empty_case_exact":f"{sum(r['predicted']==0 for r in rows if r['expected']==0)}/{sum(r['expected']==0 for r in rows)}",
            "median_case_compute_ms":round(statistics.median(r["p50_ms"] for r in rows),4),
            "offset_invariant":all(r["offset_invariant"] for r in rows)}

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--worker",action="store_true")
    parser.add_argument("--baseline",type=pathlib.Path)
    parser.add_argument("--cases",type=pathlib.Path,default=ROOT/"evaluation/v2_regression_cases.json")
    parser.add_argument("--output",type=pathlib.Path,default=ROOT/"evaluation/v2_regression_report.json")
    args=parser.parse_args()
    if args.worker:
        run_worker()
    else:
        cases=json.loads(args.cases.read_text())
        v2=run(ROOT,cases)
        result={"method":"One-to-one case-insensitive evidence-anchor substring matching; due exact on matched anchors. 25 warmed repeats per case; compute only, not HTTP or model latency. Development-authored synthetic text, not held-out real-world accuracy.",
                "v2":{"summary":summarize(v2),"cases":v2}}
        if args.baseline:
            base=run(args.baseline.resolve(),cases)
            result["baseline"]={"summary":summarize(base),"cases":base}
        args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
        print(json.dumps({k:v["summary"] for k,v in result.items() if isinstance(v,dict)}, indent=2))
