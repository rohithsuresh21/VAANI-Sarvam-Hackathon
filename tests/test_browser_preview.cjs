const assert=require("node:assert/strict");
const {draft,plan}=require("../docs/static/preview-engine.js");
const day="2026-12-29";
function check(text,r) {
  assert(r.proposed_minutes<=r.budget_minutes);
  for(const t of r.tasks)assert.equal([...text.trim()].slice(t.span.start,t.span.end).join(""),t.evidence);
  for(const span of r.ledger)assert.equal([...text.trim()].slice(span.start,span.end).join(""),span.text);
}
const note="I need to submit my lab report today. I need to revise calculus tomorrow. I might watch a movie.";
let r=draft(note,"en-IN",30,null,day);check(note,r);assert.equal(r.tasks.length,2);assert.equal(r.ledger_summary.withheld,1);assert.equal(r.proposed_minutes,30);assert.equal(r.tasks[0].due_date,day);assert.equal(r.tasks[1].due_date,"2026-12-30");
const hindi="आज assignment पूरा करना है, कल Rahul को call करना है. पुरानी meeting cancel है.";
r=draft(hindi,"hi-IN",30,null,day);check(hindi,r);assert.equal(r.tasks.length,2);assert.equal(r.tasks[1].clarification!==null,true);assert.equal(r.ledger_summary.withheld,1);
const tamil="இன்று DSA revise பண்ணனும், நாளை lab report submit பண்ணனும். Gym clothes wash பண்ணனும். Movie போகலாம், time இருந்தா.";
r=draft(tamil,"ta-IN",45,null,day);check(tamil,r);assert.equal(r.tasks.length,3);assert.equal(r.ledger_summary.withheld,1);
const cancel="I need to submit my lab report today. Actually I don't need to submit my lab report.";
r=draft(cancel,"en-IN",30,null,day);check(cancel,r);assert.equal(r.tasks.length,0);assert.equal(r.ledger_summary.withheld,2);
const emoji="🙂. I need to study today.";
r=draft(emoji,"en-IN",30,null,day);check(emoji,r);assert.equal(r.tasks.length,1);
const ambiguous="I need to submit my assignment tomorrow. Actually on Friday.";
r=draft(ambiguous,"en-IN",30,null,day);check(ambiguous,r);assert.equal(r.tasks[0].clarification!==null,true);assert.equal(r.proposed_minutes,0);
const tasks=[{id:"x",title:"X",duration_minutes:35,priority_score:60,first_step:"Start"},{id:"y",title:"Y",duration_minutes:45,priority_score:52,first_step:"Start"}];
assert.equal(plan(tasks,30).focus.length,2);assert.equal(plan(tasks,30).proposed_minutes,30);
assert.equal(plan([],30).proposed_minutes,0);
console.log("PASS: public browser preview — English, Hindi ambiguity, Tamil code-mix, cancellation, Unicode offsets, date revision, and budget planning.");
