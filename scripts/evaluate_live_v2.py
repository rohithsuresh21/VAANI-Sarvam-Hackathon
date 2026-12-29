"""Real Sarvam/hybrid stress evaluation. Requires an app server with private API key.

Calls only synthetic case notes; results distinguish Sarvam and local rule outcomes.
"""
import argparse
import concurrent.futures
import json
import pathlib
import statistics
import time
import urllib.request
import urllib.error

ROOT=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument("--url",default="http://127.0.0.1:8766")
p.add_argument("--cases",type=pathlib.Path,default=ROOT/"evaluation/v2_stress_cases.json")
p.add_argument("--output",type=pathlib.Path,default=ROOT/"evaluation/v2_live_stress_report.json")
args=p.parse_args()
cases=json.loads(args.cases.read_text())

def run(case):
    start=time.perf_counter()
    payload={"transcript":case["note"],"language":case.get("language","en-IN"),"budget_minutes":60}
    request=urllib.request.Request(args.url+"/api/analyze",method="POST",
        headers={"Content-Type":"application/json"},data=json.dumps(payload,ensure_ascii=False).encode())
    try:
        with urllib.request.urlopen(request,timeout=100) as response:
            r=json.load(response)
        waiting=list(case["expected"])
        matches=[]
        unexpected=[]
        for t in r["tasks"]:
            for i,(anchor,due) in enumerate(waiting):
                if anchor.casefold() in t["evidence"].casefold():
                    matches.append({"anchor":anchor,"origin":t["origin"],"due_exact":t["due_date"]==due})
                    waiting.pop(i)
                    break
            else:
                unexpected.append({"evidence":t["evidence"],"origin":t["origin"]})
        return {"id":case["id"],"status":"ok","expected":len(case["expected"]),"matches":matches,
                "missing":waiting,"unexpected":unexpected,"latency_ms":round((time.perf_counter()-start)*1000),
                "offset_invariant":all(case["note"][t["span"]["start"]:t["span"]["end"]]==t["evidence"] for t in r["tasks"]),
                "result":r}
    except (OSError,urllib.error.HTTPError,ValueError) as exc:
        return {"id":case["id"],"status":"error","expected":len(case["expected"]),"error":str(exc),
                "matches":[],"missing":case["expected"],"unexpected":[],"latency_ms":round((time.perf_counter()-start)*1000)}

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    results=list(pool.map(run,cases))
ok=[r for r in results if r["status"]=="ok"]
expected=sum(r["expected"] for r in results)
matched=sum(len(r["matches"]) for r in results)
extra=sum(len(r["unexpected"]) for r in results)
summary={"cases":len(results),"http_success":len(ok),"expected_anchors":expected,"matched_anchors":matched,
         "unexpected_anchors":extra,"matched_by_sarvam":sum(m["origin"]=="sarvam" for r in results for m in r["matches"]),
         "matched_by_rules":sum(m["origin"]=="rules" for r in results for m in r["matches"]),
         "matched_due_exact":sum(m["due_exact"] for r in results for m in r["matches"]),
         "median_http_ms":round(statistics.median(r["latency_ms"] for r in ok)) if ok else None,
         "all_successful_offsets_exact":all(r["offset_invariant"] for r in ok) if ok else None}
report={"method":"Synthetic authored stress cases; one-to-one case-insensitive source anchor matching; date exactness per matched anchor. Sarvam+rules live pipeline, not accuracy on natural speech.","summary":summary,"results":results}
args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(summary,indent=2))
for r in results: print(r["id"],r["status"],len(r["matches"]),"/",r["expected"],"extra",len(r["unexpected"]),r["latency_ms"],"ms")
