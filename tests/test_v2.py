import asyncio
import json
import unittest
from datetime import date
from itertools import product

from fastapi.testclient import TestClient

from app.coalesce import SingleFlight
from app.engine import merge_rules, verify_model
from app.intent import source_spans, date_mentions
from app.main import app
from app.planner import plan

TODAY = date(2026, 12, 26)

def draft(note):
    return merge_rules(note, None, TODAY, 30, "en-IN")

class LedgerTests(unittest.TestCase):
    def test_repeated_spans_exact_offsets(self):
        note = "I need to read notes. I need to read notes."
        result = draft(note)
        self.assertEqual(len(result["tasks"]), 2)
        self.assertEqual(len({t["span"]["start"] for t in result["tasks"]}), 2)
        self.assertEqual(len({t["id"] for t in result["tasks"]}), 2)

    def test_model_repeated_segment_selection(self):
        note = "I need to call Priya. I need to call Priya."
        raw = {"tasks":[{"title":"Call Priya","segment_id":1,"deadline_quote":"","urgency":"normal",
                         "minutes":15,"first_step":"Find her number.","needs_clarification":False,"question":""}],"reply":"Review."}
        result = verify_model(note, json.dumps(raw), TODAY, 30)
        self.assertEqual(result["tasks"][0]["span"]["start"], note.rindex("I need"))
        self.assertEqual(result["ledger"][1]["disposition"], "action")

    def test_decimal_and_unicode_offsets(self):
        note = "இன்று. Check the 2.5 mm gauge. Call Meera."
        spans = source_spans(note)
        self.assertEqual(spans[1].text, "Check the 2.5 mm gauge")
        for span in spans:
            self.assertEqual(note[span.start:span.end], span.text)

    def test_withdrawn_and_third_party(self):
        for note in ("I need to submit my lab report. I don't need to submit my lab report.",
                     "My friend needs to submit the lab report.", "I will not call Meera.",
                     "If I have time I will meet Meera.", "आज meeting नहीं करनी है."):
            with self.subTest(note=note):
                result = draft(note)
                self.assertEqual(result["tasks"], [])
                self.assertGreater(result["ledger_summary"]["withheld"], 0)

    def test_composite_date(self):
        self.assertEqual(date_mentions("day after tomorrow"), ["day after tomorrow"])
        self.assertEqual(draft("Submit the report day after tomorrow")["tasks"][0]["due_date"], "2026-12-28")

    def test_relative_date(self):
        self.assertEqual(draft("Pay the bill in 3 days")["tasks"][0]["due_date"], "2026-12-29")

    def test_multiple_dates_no_plan(self):
        r = draft("I need to submit today or tomorrow")
        self.assertIsNone(r["tasks"][0]["due_date"])
        self.assertTrue(r["tasks"][0]["clarification"])
        self.assertEqual(r["focus"], [])

    def test_revision_deadline_requires_review(self):
        r = draft("I need to send the report tomorrow. Actually next week instead.")
        self.assertIsNone(r["tasks"][0]["due_date"])
        self.assertTrue(r["tasks"][0]["clarification"])
        self.assertEqual(r["focus"], [])

    def test_day_and_time_keep_calendar_day(self):
        r = draft("I will renew the license tomorrow at 9 am")
        self.assertEqual(r["tasks"][0]["due_date"], "2026-12-27")

    def test_negative_must_not(self):
        self.assertEqual(draft("I must not submit the form")["tasks"], [])

    def test_repeated_quote_without_offset_rejected(self):
        from app.engine import Candidate, Extraction, verify
        c = Candidate(title="Call Priya", evidence="Call Priya", deadline_quote="", urgency="normal", minutes=10,
                      first_step="Open contacts", needs_clarification=False, question="")
        result = verify("Call Priya. Call Priya.", Extraction(tasks=[c],reply="Review"), TODAY, 30)
        self.assertEqual(len(result["tasks"]),0)
        self.assertIn("unique source offset",result["rejected"][0]["reason"])

    def test_ledger_unclassified_is_not_withheld(self):
        r = draft("I am happy. I need to study.")
        self.assertEqual(r["ledger_summary"], {"action":1, "withheld":0, "unclassified":1})

    def test_unsupported_numeric_title(self):
        note = "I need to buy pens."
        raw = {"tasks":[{"title":"Buy 50 pens","segment_id":0,"deadline_quote":"","urgency":"normal",
                         "minutes":15,"first_step":"Go to the store.","needs_clarification":False,"question":""}],"reply":"Review."}
        self.assertEqual(verify_model(note,json.dumps(raw),TODAY,30)["tasks"], [])

class PlannerTests(unittest.TestCase):
    def test_bruteforce_utility_optimality(self):
        tasks = [{"id":str(i),"title":str(i),"priority_score":p,"duration_minutes":d,"first_step":"Start.","clarification":None}
                 for i,(p,d) in enumerate([(50,25),(26,20),(15,10),(8,15)])]
        def utility(options):
            return sum((10+t["priority_score"])*(60+min(d,10)*4+max(0,d-10)) if d else 0 for t,d in zip(tasks,options))
        for budget in (10,15,20,30,45):
            blocks,used=plan(tasks,budget)
            chosen={b["task_id"]:b["minutes"] for b in blocks}
            optimal=max(utility(x) for x in product(*(range(0,t["duration_minutes"]+1,5) for t in tasks)) if sum(x)<=budget)
            self.assertEqual(utility([chosen.get(t["id"],0) for t in tasks]),optimal)
            self.assertLessEqual(used,budget)

    def test_covers_more_than_greedy(self):
        r=draft("I need to submit the report today. I need to study chemistry.")
        self.assertEqual(len(r["focus"]),2)

class SingleFlightTests(unittest.IsolatedAsyncioTestCase):
    async def test_concurrent_only_one_execution_and_cleanup(self):
        flight=SingleFlight()
        calls=0
        async def work():
            nonlocal calls
            calls+=1
            await asyncio.sleep(.02)
            return {"ok":True}
        result=await asyncio.gather(*(flight.run("same",work) for _ in range(12)))
        self.assertEqual(calls,1)
        self.assertEqual(sum(shared for _,shared in result),11)
        self.assertEqual(flight.pending,{})
        await flight.run("same",work)
        self.assertEqual(calls,2)

    async def test_cancelled_waiter_does_not_cancel_shared_work(self):
        flight=SingleFlight()
        async def work():
            await asyncio.sleep(.03)
            return 4
        a=asyncio.create_task(flight.run("same",work))
        await asyncio.sleep(.005)
        b=asyncio.create_task(flight.run("same",work))
        a.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await a
        self.assertEqual(await b,(4,True))

class ApiV2Tests(unittest.TestCase):
    def test_arbitrary_local_preview_no_key(self):
        with TestClient(app) as client:
            app.state.sarvam.key=""
            result=client.post("/api/preview",json={"transcript":"I need to pay rent tomorrow"}).json()
            self.assertEqual(result["source"],"local")
            self.assertEqual(result["trace"],[])
            self.assertEqual(result["attribution"]["sarvam_tasks"],0)
            self.assertEqual(len(result["tasks"]),1)

    def test_api_coalesces_identical_inflight_requests(self):
        import concurrent.futures
        import httpx
        from app.sarvam import Sarvam
        calls = []
        async def handler(req):
            calls.append(req.url.path)
            await asyncio.sleep(.1)
            payload = {"tasks":[{"title":"Submit report","segment_id":0,"deadline_quote":"tomorrow","urgency":"normal",
                               "minutes":15,"first_step":"Open report","needs_clarification":False,"question":""}],"reply":"Review."}
            return httpx.Response(200,json={"id":"coalesced-test","choices":[{"finish_reason":"stop","message":{"content":json.dumps(payload)}}]})
        with TestClient(app) as client:
            upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            app.state.sarvam = Sarvam(upstream,"test-only")
            body={"transcript":"Submit report tomorrow","budget_minutes":30}
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                responses=list(pool.map(lambda _:client.post("/api/analyze",json=body),range(8)))
            self.assertTrue(all(r.status_code==200 for r in responses))
            self.assertEqual(calls,["/v2/chat/completions"])
            self.assertEqual(sum(r.json()["coalesced"] for r in responses),7)
            client.portal.call(upstream.aclose)

    def test_plan_reject_duplicate_id(self):
        t={"id":"a","title":"A","duration_minutes":10,"priority_score":35,"first_step":"Open","clarification":None}
        with TestClient(app) as client:
            self.assertEqual(client.post("/api/plan",json={"tasks":[t,t],"budget_minutes":30}).status_code,422)
            response=client.post("/api/plan",json={"tasks":[t],"budget_minutes":30}).json()
            self.assertEqual(response["proposed_minutes"],10)
