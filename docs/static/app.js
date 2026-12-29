"use strict";
const $ = (id) => document.getElementById(id);
const ui = Object.fromEntries(
  [
    "connection",
    "record",
    "voice-box",
    "voice-help",
    "capture-mode",
    "record-label",
    "record-time",
    "upload",
    "transcript",
    "char-count",
    "budget",
    "language",
    "analyze",
    "preview",
    "local",
    "ledger",
    "ledger-summary",
    "ledger-list",
    "budget-summary",
    "budget-bar",
    "budget-legend",
    "alert",
    "empty",
    "result",
    "source-label",
    "result-summary",
    "metric-grounded",
    "metric-rejected",
    "metric-minutes",
    "tasks",
    "rejected",
    "reply",
    "speak",
    "player",
    "save",
    "download",
    "focus-list",
    "timer",
    "timer-title",
    "timer-toggle",
    "timer-reset",
    "saved-count",
    "saved-list",
    "clear-completed",
    "trace",
    "trace-list",
  ].map((id) => [id, $(id)]),
);
let samples = {},
  sampleKey = null,
  current = null,
  selected = new Set(),
  traces = [],
  live = false,
  busy = false;
let planRevision = 0, planPending = false;
let recorder, stream, recordInterval, recordingStart, recordingTimeout;
let saved = [], savedPlan = [];
try {
  saved = JSON.parse(localStorage.getItem("vaani.actions.v1") || "[]");
  if (!Array.isArray(saved)) saved = [];
  savedPlan = JSON.parse(localStorage.getItem("vaani.plan.v1") || "[]");
  if (!Array.isArray(savedPlan)) savedPlan = [];
} catch {
  saved = [];
}
let clock = {
  initial: 1500,
  seconds: 1500,
  taskId: null,
  running: false,
  end: 0,
  interval: null,
};
const langNames = {
  "en-IN": "English",
  "ta-IN": "Tamil",
  "hi-IN": "Hindi",
  "te-IN": "Telugu",
  "bn-IN": "Bengali",
  "kn-IN": "Kannada",
  "ml-IN": "Malayalam",
  "mr-IN": "Marathi",
  "gu-IN": "Gujarati",
  "pa-IN": "Punjabi",
  "od-IN": "Odia",
};
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}
function notice(text = "", error = false) {
  ui.alert.textContent = text;
  ui.alert.classList.toggle("error", error);
}
function setBusy(state) {
  busy = state;
  ui.analyze.disabled = state;
  ui.preview.disabled = state;
  ui.local.disabled = state;
  ui.record.disabled = state || !live;
  ui.upload.disabled = state || !live;
  ui.transcript.disabled = state;
  ui.language.disabled = state;
  ui.budget.disabled = state;
  document
    .querySelectorAll("[data-sample]")
    .forEach((button) => (button.disabled = state));
}
async function api(path, data, form = false) {
  if (typeof window.VAANIPreview === "function") return window.VAANIPreview(path, data);
  const response = await fetch(
    path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: form ? {} : { "Content-Type": "application/json" },
          body: form ? data : JSON.stringify(data),
        },
  );
  if (!response.ok) {
    let error;
    try {
      error = await response.json();
    } catch {}
    throw new Error(
      typeof error?.detail === "string"
        ? error.detail
        : "Request failed (" + response.status + ").",
    );
  }
  return response.json();
}
function updateCount() {
  ui["char-count"].textContent = ui.transcript.value.length + " / 3600";
}
function updatePreview() {
  ui.preview.hidden =
    !sampleKey ||
    ui.transcript.value !== samples[sampleKey]?.transcript;
}
function updateLive() {
  ui.connection.classList.toggle("live", live);
  ui.connection.lastElementChild.textContent = live
    ? "Live API configured"
    : "Browser preview · no live API";
  ui.analyze.textContent = live
    ? "Build live draft →"
    : "Build local draft →";
  ui.local.hidden = !live;
  ui["voice-box"].classList.toggle("capture-unavailable", !live);
  ui["voice-help"].hidden = !live;
  ui["capture-mode"].classList.toggle("local-mode", !live);
  ui["capture-mode"].textContent = live
    ? "Record or upload audio, or type your note directly."
    : "Public preview: type a note or choose an example. Voice is available in the full server-backed app.";
  ui.record.disabled = busy || !live;
  ui.upload.disabled = busy || !live;
  ui.transcript.placeholder = live
    ? "Speak or type what you need to get done, in your own language."
    : "Type what you need to get done. Use Tamil, Hindi, English, or a mix.";
  updatePreview();
}
function clearDraft() {
  current = null;
  planRevision++;
  planPending = false;
  selected.clear();
  ui.ledger.hidden = true;
  ui.empty.hidden = false;
  ui.result.hidden = true;
  ui.player.pause();
  ui.player.hidden = true;
  renderFocus();
}
function resetInputs() {
  traces = [];
  renderTrace();
  clearDraft();
}
ui.transcript.addEventListener("input", () => {
  updateCount();
  sampleKey = null;
  resetInputs();
  updatePreview();
});
document.querySelectorAll("[data-sample]").forEach((button) =>
  button.addEventListener("click", () => {
    const k = button.dataset.sample;
    if (!samples[k]) return;
    sampleKey = k;
    ui.transcript.value = samples[k].transcript;
    ui.language.value = samples[k].language;
    resetInputs();
    updateCount();
    updatePreview();
    notice(
      live
        ? "Example loaded. Build the plan using the live Sarvam model."
        : "Example loaded. Build with local rules, or load the prepared example.",
    );
  }),
);
async function processAudio(file) {
  if (!live) {
    notice(
      "Live audio needs a server API key. Try a labeled example first.",
      true,
    );
    return;
  }
  if (!file || file.size > 8 * 1024 * 1024) {
    notice("Choose an audio file smaller than 8 MB.", true);
    return;
  }
  setBusy(true);
  notice("Saaras is transcribing your audio…");
  try {
    const form = new FormData();
    form.append("file", file);
    const result = await api("/api/transcribe", form, true);
    resetInputs();
    ui.transcript.value = result.transcript;
    sampleKey = null;
    if (langNames[result.language]) ui.language.value = result.language;
    traces = [result.trace];
    renderTrace();
    updateCount();
    updatePreview();
    notice("Transcript ready. Review the words, then build your plan.");
  } catch (e) {
    notice(e.message, true);
  } finally {
    setBusy(false);
    ui.upload.value = "";
  }
}
ui.upload.addEventListener("change", async () => {
  const file = ui.upload.files[0];
  if (!file) return;
  if (busy) return;
  try {
    const duration = await getDuration(file);
    if (duration > 30.5) {
      notice("Audio must be 30 seconds or shorter.", true);
      ui.upload.value = "";
      return;
    }
  } catch {}
  await processAudio(file);
});
function getDuration(file) {
  return new Promise((resolve, reject) => {
    const a = document.createElement("audio"),
      url = URL.createObjectURL(file);
    a.preload = "metadata";
    a.onloadedmetadata = () => {
      URL.revokeObjectURL(url);
      resolve(a.duration);
    };
    a.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("metadata unavailable"));
    };
    a.src = url;
    setTimeout(() => {
      URL.revokeObjectURL(url);
      reject(new Error("metadata timeout"));
    }, 2000);
  });
}
ui.record.addEventListener("click", async () => {
  if (recorder?.state === "recording") {
    recorder.stop();
    return;
  }
  if (!live) {
    notice("Configure the server API key to enable live recording.", true);
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    notice(
      "Microphone access requires HTTPS or localhost with a supported browser. Upload a file instead.",
      true,
    );
    return;
  }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    recorder = new MediaRecorder(stream);
    const parts = [];
    recorder.ondataavailable = (e) => {
      if (e.data.size) parts.push(e.data);
    };
    recorder.onstop = async () => {
      clearInterval(recordInterval);
      clearTimeout(recordingTimeout);
      stream.getTracks().forEach((t) => t.stop());
      ui.record.classList.remove("recording");
      ui["record-label"].textContent = "Record a note";
      ui.record.setAttribute("aria-label", "Start voice recording");
      ui["record-time"].parentElement.classList.remove("recording");
      ui["record-time"].textContent = "00:00";
      ui.analyze.disabled = false;
      if (parts.length) {
        const type = recorder.mimeType || "audio/webm";
        await processAudio(
          new File(parts, type.includes("mp4") ? "voice.m4a" : "voice.webm", {
            type,
          }),
        );
      }
    };
    recorder.start();
    recordingStart = Date.now();
    ui.record.classList.add("recording");
    ui["record-time"].parentElement.classList.add("recording");
    ui["record-label"].textContent = "Stop recording";
    ui.record.setAttribute("aria-label", "Stop recording");
    ui.analyze.disabled = true;
    notice("Recording… your audio is sent only after you stop.");
    recordInterval = setInterval(() => {
      const sec = Math.min(
        30,
        Math.floor((Date.now() - recordingStart) / 1000),
      );
      ui["record-time"].textContent = "00:" + String(sec).padStart(2, "0");
    }, 150);
    recordingTimeout = setTimeout(() => {
      if (recorder.state === "recording") recorder.stop();
    }, 29000);
  } catch (e) {
    stream?.getTracks().forEach((t) => t.stop());
    notice(
      "Microphone unavailable. You can upload an audio clip or type instead.",
      true,
    );
  }
});
async function analyze(mode) {
  if (busy || recorder?.state === "recording") return;
  const transcript = ui.transcript.value.trim();
  if (transcript.length < 2) {
    notice("Record or type a note first.", true);
    ui.transcript.focus();
    return;
  }
  const kind = mode || (live ? "live" : "local");
  setBusy(true);
  notice(kind === "live" ? "Sarvam 105B is extracting tasks and evidence…" : "Preparing a draft without a Sarvam request…");
  try {
    const data = { transcript, language: ui.language.value, budget_minutes: Number(ui.budget.value) };
    const result = kind === "fixture"
      ? await api("/api/sample", {key: sampleKey, budget_minutes: data.budget_minutes})
      : await api(kind === "live" ? "/api/analyze" : "/api/preview", data);
    current = result;
    planRevision++;
    planPending = false;
    selected = new Set(result.tasks.filter((t) => !t.clarification).map((t) => t.id));
    traces = kind === "live" ? traces.filter((t) => t.stage === "speech-to-text").concat(result.trace) : [];
    renderResult();
    renderLedger();
    renderTrace();
    renderFocus();
    renderBudget();
    notice(result.warning || (kind === "fixture" ? "Prepared example — no Sarvam calls were made." : "Draft ready. Review each action before confirming."));
  } catch (e) {
    notice(e.message, true);
  } finally {
    setBusy(false);
  }
}
ui.analyze.addEventListener("click", () => analyze());
ui.preview.addEventListener("click", () => analyze("fixture"));
ui.local.addEventListener("click", () => analyze("local"));
ui.budget.addEventListener("change", () => { if (current) replan(); });
ui.language.addEventListener("change", () => { if (current) clearDraft(); });

function renderLedger() {
  ui.ledger.hidden = !current?.ledger?.length;
  ui["ledger-list"].replaceChildren();
  if (!current?.ledger) return;
  const summary = current.ledger_summary;
  ui["ledger-summary"].textContent = summary.action + " used · " + summary.withheld + " withheld · " + summary.unclassified + " other";
  for (const span of current.ledger) {
    const row = el(span.task_ids.length ? "button" : "div", "ledger-row " + span.disposition);
    if (span.task_ids.length) row.type = "button";
    row.id = "source-" + span.id;
    row.append(el("span", "reference", String(span.id + 1).padStart(2, "0")),
      el("span", "ledger-text", span.text),
      el("span", "ledger-status", span.reason?.replaceAll("_", " ") || (span.disposition === "action" ? "Evidence" : "Unclassified")));
    if (span.task_ids.length) row.addEventListener("click", () => highlightTask(span.task_ids[0], span.id));
    ui["ledger-list"].append(row);
  }
}
function highlightTask(taskId, spanId) {
  const task = $("task-" + taskId);
  document.querySelectorAll(".highlighted").forEach(e => e.classList.remove("highlighted"));
  if (task) { task.classList.add("highlighted"); task.scrollIntoView({block:"nearest", behavior:"smooth"}); task.focus({preventScroll:true}); }
  $("source-" + spanId)?.classList.add("highlighted");
}
function focusSource(spanId) {
  document.querySelectorAll(".highlighted").forEach(e => e.classList.remove("highlighted"));
  const row = $("source-" + spanId);
  if (row) { row.classList.add("highlighted"); row.scrollIntoView({block:"nearest", behavior:"smooth"}); row.focus({preventScroll:true}); }
}
function renderBudget() {
  const budget = current?.budget_minutes || Number(ui.budget.value);
  const used = current?.proposed_minutes || 0;
  ui["budget-summary"].textContent = used + " / " + budget + " min";
  ui["budget-bar"].replaceChildren();
  ui["budget-legend"].replaceChildren();
  for (const [i,b] of (current?.focus || []).entries()) {
    const block = el("div", "budget-block tone-" + (i % 3), b.minutes + "m");
    block.style.flexGrow = b.minutes;
    block.title = b.title + " · " + b.minutes + " min";
    ui["budget-bar"].append(block);
    const legend = el("span", "budget-key tone-" + (i % 3), b.title + " · " + b.minutes + "m");
    ui["budget-legend"].append(legend);
  }
  if (used < budget) {
    const free = el("div", "budget-block free", (budget-used) + "m free");
    free.style.flexGrow = budget-used;
    ui["budget-bar"].append(free);
  }
  ui["budget-bar"].setAttribute("aria-label", used + " allocated minutes, " + (budget-used) + " minutes free");
}
async function replan() {
  if (!current) return;
  const draft = current, revision = ++planRevision;
  planPending = true;
  updateSave();
  const tasks = draft.tasks.filter(t => selected.has(t.id)).map(t => ({
    id:t.id, title:t.title, duration_minutes:t.duration_minutes,
    priority_score:t.priority_score, first_step:t.first_step, clarification:t.clarification
  }));
  try {
    const result = await api("/api/plan", {tasks, budget_minutes:Number(ui.budget.value)});
    if (revision !== planRevision || current !== draft) return;
    Object.assign(current, result);
    ui["metric-minutes"].textContent = current.proposed_minutes;
    renderBudget();
    renderFocus();
  } catch(e) {
    if (revision === planRevision) {
      current.focus = [];
      current.proposed_minutes = 0;
      renderBudget();
      renderFocus();
      notice("Unable to update focus budget. " + e.message, true);
    }
  } finally {
    if (revision === planRevision) { planPending = false; updateSave(); }
  }
}
function renderResult() {
  if (!current) return;
  ui.empty.hidden = true;
  ui.result.hidden = false;
  ui["source-label"].textContent =
    current.source === "live"
      ? "LIVE · SARVAM 105B"
      : current.source === "hybrid"
        ? "LIVE · HYBRID DRAFT"
        : current.source === "rules"
          ? "RULE-BASED RECOVERY"
          : current.source === "local" ? "BROWSER RULES · NO API" : "LABELED EXAMPLE · NOT LIVE";
  ui["source-label"].classList.toggle(
    "fixture",
    current.source === "fixture" || current.source === "rules" || current.source === "local",
  );
  ui["result-summary"].textContent =
    (langNames[current.language] || current.language) + " · Review required";
  ui["metric-grounded"].textContent = current.verification.grounded;
  ui["metric-rejected"].textContent = current.ledger_summary?.withheld ?? current.verification.rejected;
  ui["metric-minutes"].textContent = current.proposed_minutes;
  ui.tasks.replaceChildren();
  for (const t of current.tasks) {
    const card = el("article", "task"),
      checkbox = el("input");
    checkbox.type = "checkbox";
    checkbox.checked = selected.has(t.id);
    checkbox.setAttribute("aria-label", "Confirm " + t.title);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) selected.add(t.id);
      else selected.delete(t.id);
      updateSave();
      replan();
    });
    card.id = "task-" + t.id;
    card.tabIndex = -1;
    card.append(checkbox);
    const body = el("div");
    const header = el("div", "task-top");
    header.append(
      el("div", "task-title", t.title),
      el(
        "span",
        "task-meta",
        t.duration_minutes +
          (t.origin === "rules" ? " min starter · rule" : " min est."),
      ),
    );
    body.append(header);
    const evidence = el("div", "task-evidence");
    const refs = (current.ledger || []).filter(s => s.task_ids.includes(t.id));
    for (const ref of refs) {
      const button = el("button", "reference", String(ref.id + 1).padStart(2,"0"));
      button.type = "button";
      button.setAttribute("aria-label", "View source reference " + (ref.id + 1));
      button.addEventListener("click", () => focusSource(ref.id));
      evidence.append(button);
    }
    evidence.append(el("span", "", "“" + t.evidence + "”"));
    body.append(evidence);
    if (t.deadline_quote)
      body.append(
        el(
          "div",
          "task-date",
          t.due_date
            ? "Due " + t.due_date + " · from “" + t.deadline_quote + "”"
            : "Deadline needs review: “" + t.deadline_quote + "”",
        ),
      );
    if (t.clarification)
      body.append(el("div", "task-warning", t.clarification + " · Excluded from focus plan."));
    body.append(el("p", "task-step", "Start with: " + t.first_step));
    card.append(body);
    ui.tasks.append(card);
  }
  if (!current.tasks.length)
    ui.tasks.append(
      el(
        "p",
        "empty-inline",
        "No grounded action was found. Try clarifying your note.",
      ),
    );
  ui.rejected.hidden = !current.rejected.length;
  ui.rejected.replaceChildren(
    ...current.rejected.map((t) => el("div", "", t.title + " — " + t.reason)),
  );
  ui.reply.textContent = current.reply;
  ui.speak.disabled = current.source === "fixture" || current.source === "local" || !live;
  ui.speak.textContent = "Listen";
  ui.player.pause();
  ui.player.hidden = true;
  updateSave();
}
function updateSave() {
  ui.save.disabled = !selected.size || planPending;
  ui.save.firstChild.textContent =
    "Confirm " +
    selected.size +
    " action" +
    (selected.size === 1 ? "" : "s") +
    " ";
}
ui.speak.addEventListener("click", async () => {
  if (!current || current.source === "fixture" || current.source === "local") return;
  ui.speak.disabled = true;
  ui.speak.textContent = "Generating…";
  try {
    const result = await api("/api/speak", {
      text: current.reply,
      language: current.language,
    });
    traces = traces
      .filter((t) => t.stage !== "text-to-speech")
      .concat(result.trace);
    renderTrace();
    ui.player.src = "data:audio/wav;base64," + result.audio;
    ui.player.hidden = false;
    ui.player.play().catch(() => {});
    notice("Bulbul audio is ready.");
  } catch (e) {
    notice(e.message, true);
  } finally {
    ui.speak.disabled = false;
    ui.speak.textContent = "Listen";
  }
});
function persist() {
  try {
    localStorage.setItem("vaani.actions.v1", JSON.stringify(saved));
    savedPlan = savedPlan.filter(b => saved.some(t => t.id === b.task_id && !t.done));
    localStorage.setItem("vaani.plan.v1", JSON.stringify(savedPlan));
  } catch {
    notice("This browser could not save actions.", true);
  }
}
ui.save.addEventListener("click", () => {
  if (!current || planPending) return;
  let added = 0;
  for (const task of current.tasks.filter((t) => selected.has(t.id))) {
    if (!saved.some((s) => s.id === task.id)) {
      saved.push({
        ...task,
        done: false,
        confirmedAt: new Date().toISOString(),
        source: current.source,
      });
      added++;
    }
  }
  savedPlan = current.focus.filter(b => selected.has(b.task_id));
  persist();
  renderSaved();
  renderFocus();
  notice(
    added + " action" + (added === 1 ? "" : "s") + " confirmed on this device.",
  );
});
ui.download.addEventListener("click", () => {
  if (!current) return;
  const artifact = {
    ...current,
    confirmed_ids: [...selected],
    note: "Evidence verification helps ground drafts; user still reviews meaning and estimates.",
  };
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(artifact, null, 2)], { type: "application/json" }),
  );
  const a = el("a");
  a.href = url;
  a.download = "vaani-action-draft.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 200);
});
function renderTrace() {
  ui.trace.hidden = !traces.length;
  ui["trace-list"].replaceChildren(
    ...traces.map((t) => {
      const row = el("div", "trace-row"),
        left = el("strong", "", t.stage + " · " + t.model),
        right = el(
          "span",
          "",
          t.latency_ms +
            " ms" +
            (t.request_id ? " · " + String(t.request_id).slice(0, 12) : ""),
        );
      row.append(left, right);
      return row;
    }),
  );
}
function renderFocus() {
  ui["focus-list"].replaceChildren();
  const blocks = current ? current.focus : savedPlan.filter(b => saved.some(t => t.id === b.task_id && !t.done));
  if (!blocks?.length) {
    ui["focus-list"].append(el("p", "empty-inline", "No focus blocks yet."));
    return;
  }
  for (const b of blocks) {
    const row = el("div", "focus-item"),
      content = el("div");
    content.append(
      el("strong", "", b.title),
      el("span", "", b.minutes + " min · " + b.first_step),
    );
    const button = el("button", "outline", "Start");
    button.disabled = !saved.some((t) => t.id === b.task_id && !t.done);
    button.addEventListener("click", () => {
      stopClock();
      clock.initial = b.minutes * 60;
      clock.seconds = clock.initial;
      clock.taskId = b.task_id;
      ui["timer-title"].textContent = b.title;
      ui["timer-toggle"].disabled = false;
      updateClock();
      startClock();
    });
    row.append(content, button);
    ui["focus-list"].append(row);
  }
}
function renderSaved() {
  ui["saved-count"].textContent = saved.filter((t) => !t.done).length;
  ui["saved-list"].replaceChildren();
  if (!saved.length) {
    ui["saved-list"].append(
      el("p", "empty-inline", "Confirmed actions will stay on this device."),
    );
    return;
  }
  for (const t of saved) {
    const item = el("div", "saved-item" + (t.done ? " done" : "")),
      box = el("input");
    box.type = "checkbox";
    box.checked = t.done;
    box.setAttribute("aria-label", "Mark " + t.title + " completed");
    box.addEventListener("change", () => {
      t.done = box.checked;
      persist();
      renderSaved();
      renderFocus();
      if (t.done && clock.taskId === t.id) {
        stopClock();
        clock.taskId = null;
        ui["timer-toggle"].disabled = true;
        ui["timer-title"].textContent = "Choose a confirmed focus block.";
      }
    });
    const name = el(
      "span",
      "",
      t.title +
        " · " +
        t.duration_minutes +
        (t.origin === "rules" ? " min starter · rule" : " min est."),
    );
    const remove = el("button", "", "Remove");
    remove.addEventListener("click", () => {
      saved = saved.filter((s) => s.id !== t.id);
      if (clock.taskId === t.id) {
        stopClock();
        clock.taskId = null;
        ui["timer-toggle"].disabled = true;
        ui["timer-title"].textContent = "Choose a confirmed focus block.";
      }
      persist();
      renderSaved();
      renderFocus();
    });
    item.append(box, name, remove);
    ui["saved-list"].append(item);
  }
}
ui["clear-completed"].addEventListener("click", () => {
  saved = saved.filter((t) => !t.done);
  persist();
  renderSaved();
  renderFocus();
});
function updateClock() {
  ui.timer.textContent =
    String(Math.floor(clock.seconds / 60)).padStart(2, "0") +
    ":" +
    String(clock.seconds % 60).padStart(2, "0");
  ui["timer-toggle"].textContent = clock.running ? "Pause" : "Start";
}
function startClock() {
  if (!clock.taskId || clock.seconds <= 0) return;
  clock.running = true;
  clock.end = Date.now() + clock.seconds * 1000;
  clock.interval = setInterval(() => {
    clock.seconds = Math.max(0, Math.ceil((clock.end - Date.now()) / 1000));
    if (clock.seconds === 0) {
      stopClock();
      ui["timer-title"].textContent =
        "Focus block complete. Take a moment to review.";
    }
    updateClock();
  }, 200);
  updateClock();
}
function stopClock() {
  if (clock.running)
    clock.seconds = Math.max(0, Math.ceil((clock.end - Date.now()) / 1000));
  clearInterval(clock.interval);
  clock.running = false;
  updateClock();
}
ui["timer-toggle"].addEventListener("click", () =>
  clock.running ? stopClock() : startClock(),
);
ui["timer-reset"].addEventListener("click", () => {
  stopClock();
  clock.seconds = clock.initial;
  updateClock();
});
(async () => {
  renderSaved();
  renderFocus();
  try {
    const [status, examples] = await Promise.all([
      api("/api/status"),
      api("/api/samples"),
    ]);
    live = status.live_configured;
    samples = examples;
    updateLive();
  } catch (e) {
    notice("Unable to connect to the backend.", true);
    ui.connection.lastElementChild.textContent = "Server unavailable";
    ui["capture-mode"].textContent = "Unable to verify the server. Start or reconnect to VAANI to build a plan.";
    ui.record.disabled = true;
    ui.upload.disabled = true;
  }
})();
