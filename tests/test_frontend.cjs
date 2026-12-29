const assert = require("node:assert/strict");
const fs = require("node:fs");
const { JSDOM } = require("jsdom");

const wait = () => new Promise((r) => setTimeout(r, 15));
async function main() {
  const note = "I need to study today.";
  const task = {
    id: "test-task",
    title: "Study",
    evidence: "study today",
    deadline_quote: "today",
    due_date: "2026-12-26",
    duration_minutes: 15,
    urgency: "high",
    first_step: "Open notes",
    clarification: null,
    origin: "fixture",
  };
  const dom = new JSDOM(fs.readFileSync("app/static/index.html", "utf8"), {
    url: "http://127.0.0.1:8000/",
    runScripts: "outside-only",
  });
  const w = dom.window;
  w.HTMLMediaElement.prototype.pause = () => {};
  w.fetch = async (path) => ({
    ok: true,
    json: async () => {
      if (path === "/api/status") return { live_configured: false };
      if (path === "/api/samples")
        return { english: { transcript: note, language: "en-IN" } };
      if (path === "/api/sample")
        return {
          source: "fixture",
          language: "en-IN",
          transcript: note,
          tasks: [task],
          rejected: [],
          focus: [
            {
              task_id: task.id,
              title: task.title,
              minutes: 15,
              first_step: task.first_step,
            },
          ],
          proposed_minutes: 15,
          verification: { grounded: 1, rejected: 0, candidates: 1 },
          reply: "Review your task.",
          trace: [],
        };
      throw new Error("Unexpected endpoint " + path);
    },
  });
  w.eval(fs.readFileSync("app/static/app.js", "utf8"));
  await wait();
  const $ = (id) => w.document.getElementById(id);
  assert.match($("connection").textContent, /Local draft/);
  assert.equal($("record").disabled, true);
  assert.equal($("upload").disabled, true);
  assert.match($("capture-mode").textContent, /Type your note/);
  w.document.querySelector('[data-sample="english"]').click();
  assert.equal($("transcript").value, note);
  $("preview").click();
  await wait();
  assert.equal($("result").hidden, false);
  assert.equal($("record").disabled, true);
  assert.equal($("upload").disabled, true);
  assert.match($("source-label").textContent, /NOT LIVE/);
  assert.equal($("metric-grounded").textContent, "1");
  assert.equal($("speak").disabled, true);
  assert.equal($("focus-list").querySelector("button").disabled, true);
  $("save").click();
  assert.equal($("saved-count").textContent, "1");
  assert.equal(
    JSON.parse(w.localStorage.getItem("vaani.actions.v1")).length,
    1,
  );
  assert.equal($("focus-list").querySelector("button").disabled, false);
  $("focus-list").querySelector("button").click();
  assert.equal($("timer-toggle").textContent, "Pause");
  $("timer-reset").click();
  assert.equal($("timer").textContent, "15:00");
  $("saved-list").querySelector("input").click();
  assert.equal($("saved-count").textContent, "0");
  $("clear-completed").click();
  assert.equal(
    JSON.parse(w.localStorage.getItem("vaani.actions.v1")).length,
    0,
  );
  $("transcript").value = "Edited note";
  $("transcript").dispatchEvent(new w.Event("input"));
  assert.equal($("result").hidden, true);
  dom.window.close();
  console.log(
    "PASS: DOM interaction simulation — example, draft, provenance, approval, persistence, timer, completion, clearing, editing.",
  );
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
