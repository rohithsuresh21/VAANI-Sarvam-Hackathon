"use strict";
(function(root) {
  const actions = "submit|revise|finish|complete|call|email|write|read|buy|wash|clean|send|prepare|study|review|pay|book|attend|practice|start|upload|meet|return|collect|check|deliver|cancel|bring|schedule|renew|apply|print";
  const boundary = new RegExp("[.!?](?=\\s|$)|[;\\n।]+|,(?=\\s)|\\s+and\\s+(?=(?:" + actions + "|need to|have to|must|will)\\b)|\\s+(?=(?:but|however|actually|instead)\\s+)", "gi");
  const blocks = [
    ["instruction_like", /\b(?:ignore\s+(?:(?:all|previous|prior|the)\s+)*instructions|system prompt|developer message|output\s+(?:only\s+)?(?:json|a fake)|override\s+instructions)\b/i],
    ["conditional", /\b(?:might|maybe|hypothetical|fictional|unless|if\s+(?:I|we|he|she|they|there)\b|perhaps|could\s+possibly)\b|நேரம் இருந்தா|time இருந்தா|अगर समय|agar time/i],
    ["withdrawn", /\b(?:cancelled|canceled|cancel\s+hai|no\s+need\s+to|don't\s+need\s+to|do\s+not\s+need\s+to|not\s+going\s+to|won't|will\s+not|must\s+not|should\s+not|cannot|can't|don't\s+have\s+to|not\s+required|never\s+mind|no\s+longer)\b|cancel\s+है|नहीं करना|नहीं करनी|मत करना|வேண்டாம்|பண்ண வேண்டாம்|பண்ணணும் இல்ல|vendam|venam/i],
    ["completed", /\b(?:already\s+(?:submitted|finished|completed|paid|called|sent|done|washed|booked)|(?:finished|completed|submitted|paid|sent)\s+.*\byesterday|I\s+(?:had|used)\s+to)\b|हो गया|कर लिया|முடிச்சுட்டேன்|முடிந்தது|mudichiten/i],
    ["reported", /\b(?:he|she|they|my\s+(?:friend|brother|sister|roommate|colleague|mom|dad))\s+(?:needs?\s+to|has\s+to|have\s+to|must|will|should)\b|\b(?:said|told me)\s+(?:that\s+)?(?:he|she|they)\b/i]
  ];
  const dates = /\b(?:day\s+after\s+tomorrow|in\s+\d{1,3}\s+days?|next\s+(?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:next|this)\s+(?:week|month)|today|tomorrow|yesterday|aaj|kal|parso|innaiku|innikku|iniku|inniku|naalai|naalaiku|naaliku|\d{4}-\d{2}-\d{2}|\d{1,2}\/\d{1,2}(?:\/\d{2,4})?|(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d{1,2}(?::\d{2})?\s*(?:am|pm))\b|நாளை மறுநாள்|நாளை|இன்று|நேற்று|परसों|आज|कल|ఈరోజు|రేపు/gi;
  const stop = new Set("i need to have must will should the my a an this that today tomorrow actually however but instead don't not no longer cancelled canceled cancel already if and for on by in days day want going now please have go needto".split(" "));
  const replies = {"en-IN":"Review these source-grounded draft actions and choose a small first step.","ta-IN":"இந்த வேலைகளைச் சரிபார்த்து, முதலில் ஒரு சிறிய படியைத் தேர்ந்தெடுங்கள்.","hi-IN":"इन कामों की सूची जाँचें और पहला छोटा कदम चुनें।","te-IN":"ఈ పనులను పరిశీలించి, మొదటి చిన్న అడుగు ఎంచుకోండి."};
  const cp = s => [...s].length;
  function spans(text) {
    const out=[];
    let previous=0;
    function add(a,b) {
      const raw=text.slice(a,b), trimmed=raw.trim();
      if(!trimmed) return;
      const index=a+raw.indexOf(trimmed), start=cp(text.slice(0,index));
      out.push({id:out.length,start,end:start+cp(trimmed),text:trimmed,offset:index});
    }
    for(const m of text.matchAll(boundary)){add(previous,m.index);previous=m.index+m[0].length;}
    add(previous,text.length);
    return out;
  }
  function withheld(text) {
    for(const [label,re] of blocks) if(re.test(text)) return label;
    if(/\b[A-Z][a-z]+\s+(?:needs?\s+to|has\s+to|have\s+to|must|will|should)\b/.test(text)) return "reported";
    return null;
  }
  function commitment(text) {
    return /\b(?:I\s+(?:need\s+to|have\s+to|must|will|should)|I\s+promised\s+.{1,50}\s+I[’']d|told\s+me\s+to|remind\s+me\s+to|need\s+to|gotta|karna hai|karni hai|pannanum|pananum|seiyanum)\b|பண்ணனும்|பண்ணணும்|படிப்பேன்|வேண்டும்|செய்யணும்|செய்ய வேண்டும்|करना है|करनी है|करने हैं|करना होगा|पढ़ना है|पढ़नी है|जाना है|चाहिए|చేయాలి|చదవాలి/i.test(text) ||
      new RegExp("^(?:(?:today|tomorrow|actually|instead|but|however)\\s+)*(?:"+actions+")\\b","i").test(text);
  }
  function mentions(text) {
    const all=[...text.matchAll(dates)].map(x=>x[0]);
    const calendar=all.filter(x=>!/^\d{1,2}(?::\d{2})?\s*(?:am|pm)$/i.test(x));
    return calendar.length?calendar:all;
  }
  function todayISO() {
    const p = new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());
    const o=Object.fromEntries(p.map(x=>[x.type,x.value]));
    return o.year+"-"+o.month+"-"+o.day;
  }
  function plusDate(day,n){const d=new Date(day+"T00:00:00Z");d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);}
  function resolve(q,day) {
    q=q.toLowerCase().trim().replace(/\s+/g," ");
    if(["today","இன்று","आज","ఈరోజు","aaj","innaiku","innikku","iniku","inniku"].includes(q))return day;
    if(["tomorrow","நாளை","రేపు","naalai","naalaiku","naaliku"].includes(q))return plusDate(day,1);
    if(["day after tomorrow","நாளை மறுநாள்"].includes(q))return plusDate(day,2);
    const m=q.match(/^in (\d{1,3}) days?$/);if(m)return plusDate(day,+m[1]);
    if(/^\d{4}-\d{2}-\d{2}$/.test(q)){const d=new Date(q+"T00:00:00Z");if(!isNaN(d)&&d.toISOString().slice(0,10)===q)return q;}
    return null;
  }
  function tokenSet(text){return new Set((text.normalize("NFKC").toLowerCase().match(/[a-z0-9]+/g)||[]).filter(x=>!stop.has(x)));}
  function revisions(ss) {
    const superseded=new Map(), changed=new Map();
    for(let i=0;i<ss.length;i++){
      if(withheld(ss[i].text)==="withdrawn"){
        const tokens=tokenSet(ss[i].text);
        for(let j=0;j<i;j++){const p=tokenSet(ss[j].text), overlap=[...p].filter(t=>tokens.has(t)).length;if(tokens.size>=2&&p.size>=2&&overlap>=2&&overlap/p.size>=.8)superseded.set(j,i);}
      }
      if(i>0&&/^(?:actually|instead|rather|correction)\b/i.test(ss[i].text)&&mentions(ss[i].text).length&&mentions(ss[i-1].text).length&&!commitment(ss[i].text))changed.set(i-1,i);
    }
    return {superseded,changed};
  }
  function lexCompare(a,b){for(let i=0;i<Math.min(a.length,b.length);i++)if(a[i]!==b[i])return a[i]-b[i];return a.length-b.length;}
  function plan(tasks,budget){
    const eligible=tasks.filter(t=>!t.clarification).sort((a,b)=>b.priority_score-a.priority_score).slice(0,16);
    let states=new Map([[0,{u:0,blocks:[]}]]);
    for(const t of eligible){
      const maximum=Math.min(25,t.duration_minutes,budget),opts=[0];for(let d=5;d<=maximum;d+=5)opts.push(d);if(maximum>=5&&!opts.includes(maximum))opts.push(maximum);
      const next=new Map(),w=10+Math.min(100,Math.max(0,t.priority_score));
      for(const [used,s] of states)for(const d of opts){
        const total=used+d;if(total>budget)continue;
        const gain=d?w*(60+4*Math.min(d,10)+Math.max(0,d-10)):0;
        const cand={u:s.u+gain,blocks:[...s.blocks,d]}, old=next.get(total);
        if(!old||cand.u>old.u||cand.u===old.u&&lexCompare(cand.blocks,old.blocks)>0)next.set(total,cand);
      }
      states=next;
    }
    let best=[0,{u:0,blocks:[]}];
    for(const x of states)if(x[1].u>best[1].u||x[1].u===best[1].u&&(x[0]>best[0]||x[0]===best[0]&&lexCompare(x[1].blocks,best[1].blocks)>0))best=x;
    return {budget_minutes:budget,proposed_minutes:best[0],focus:eligible.flatMap((t,i)=>best[1].blocks[i]?[{task_id:t.id,title:t.title,minutes:best[1].blocks[i],first_step:t.first_step,reason:"Priority and starter-block coverage"}]:[])};
  }
  function draft(text,language,budget,fixture=null,day=todayISO()){
    text=text.trim();if(cp(text)<2||cp(text)>3600)throw new Error("Enter a note of 2–3600 characters.");
    const ss=spans(text), {superseded,changed}=revisions(ss), tasks=[], rejected=[];
    const candidates=fixture?fixture.tasks.map(c=>({...c,offset:text.indexOf(c.evidence)})):ss.filter(s=>cp(s.text)>=2&&cp(s.text)<=600&&!withheld(s.text)&&!superseded.has(s.id)&&commitment(s.text)).slice(0,8).map(s=>{
      let title=s.text.replace(/^(?:today\s+|tomorrow\s+)?I\s+(?:need to|have to|must|will|should)\s+/i,"").trim();
      if(cp(title)>107)title=[...title].slice(0,107).join("")+"…";
      title=title[0].toUpperCase()+title.slice(1);
      const ds=mentions(s.text);
      return {title,evidence:s.text,offset:s.offset,deadline_quote:ds.length===1?ds[0]:"",urgency:ds.length===1&&["today","இன்று","आज","aaj"].includes(ds[0].toLowerCase())?"high":"normal",minutes:15,first_step:"Set a 15-minute starter block and open the materials you need.",needs_clarification:ds.length>1,question:ds.length>1?"More than one deadline appears in this source span; please confirm.":""};
    });
    const used=new Set();
    for(const c of candidates){
      if(c.offset<0||text.slice(c.offset,c.offset+c.evidence.length)!==c.evidence)continue;
      const start=cp(text.slice(0,c.offset)),end=start+cp(c.evidence),related=ss.filter(s=>s.start<end&&start<s.end);
      const reason=related.some(s=>superseded.has(s.id))?"superseded":withheld(c.evidence)||related.map(s=>withheld(s.text)).find(Boolean);
      if(reason){rejected.push({title:c.title,reason:"Source withheld: "+reason,span:{start,end}});continue;}
      const key=start+":"+c.title.toLowerCase();if(used.has(key))continue;used.add(key);
      const ds=mentions(c.evidence), distinct=new Set(ds.map(x=>x.toLowerCase()));
      const quote=ds.length===1?ds[0]:c.deadline_quote||ds[0]||"";
      let due=distinct.size<=1&&quote?resolve(quote,day):null;
      let clarification=c.needs_clarification||Boolean(quote&&!due)||distinct.size>1,question=c.question;
      if(related.some(s=>changed.has(s.id))){due=null;clarification=true;question="A later source span changes this deadline. Confirm the intended date.";}
      const gap=due?(Date.parse(due)-Date.parse(day))/86400000:null;
      let score=({high:26,normal:13,low:2}[c.urgency]||13)+(gap===null?0:gap<=0?35:gap===1?24:gap<=7?8:0)+Math.max(0,15-Math.floor(c.minutes/5))-(clarification?12:0);
      const id="p"+start+"-"+end+"-"+[...c.title].reduce((a,ch)=>(Math.imul(a,31)+ch.codePointAt(0))>>>0,0).toString(16);
      tasks.push({id,title:c.title,evidence:c.evidence,span:{start,end},deadline_quote:quote,due_date:due,duration_minutes:c.minutes,urgency:c.urgency,first_step:c.first_step,clarification:clarification?question||"Confirm the intended deadline or missing details.":null,priority_score:score,status:"needs_review",origin:fixture?"fixture":"rules"});
    }
    tasks.sort((a,b)=>b.priority_score-a.priority_score||a.span.start-b.span.start);
    const ledger=ss.map(s=>{
      const {offset,...span}=s,matches=tasks.filter(t=>span.start<t.span.end&&t.span.start<span.end).map(t=>t.id);
      const reason=superseded.has(s.id)?"superseded by source "+(superseded.get(s.id)+1):withheld(s.text);
      return {...span,task_ids:matches,disposition:matches.length?"action":reason?"withheld":"unclassified",reason:reason||([...changed.values()].includes(s.id)?"deadline revision":null)};
    });
    const ledger_summary=Object.fromEntries(["action","withheld","unclassified"].map(k=>[k,ledger.filter(s=>s.disposition===k).length]));
    return {source:fixture?"fixture":"local",language,transcript:text,tasks,rejected,...plan(tasks,budget),ledger,ledger_summary,verification:{grounded:tasks.length,candidates:candidates.length,rejected:rejected.length},attribution:{sarvam_tasks:0,rule_tasks:fixture?0:tasks.length},reply:fixture?fixture.reply:replies[language]||replies["en-IN"],trace:[],warning:fixture?"Prepared example — no Sarvam calls were made.":"Browser-only local rules; no Sarvam request was made. Coverage is limited. Review every action."};
  }
  async function api(path,data){
    if(path==="/api/status")return {live_configured:false,models:[]};
    const examples=root.VAANI_EXAMPLES;
    if(path==="/api/samples")return Object.fromEntries(Object.entries(examples).map(([k,v])=>[k,{transcript:v.transcript,language:v.language}]));
    if(path==="/api/plan")return plan(data.tasks,Number(data.budget_minutes));
    if(path==="/api/preview")return draft(data.transcript,data.language,Number(data.budget_minutes));
    if(path==="/api/sample"){const f=examples[data.key];if(!f)throw new Error("Unknown example");return draft(f.transcript,f.language,Number(data.budget_minutes),f);}
    throw new Error("Live Sarvam calls require the full local server.");
  }
  root.VAANIPreview=api;
  if(typeof module!=="undefined")module.exports={draft,plan,spans,withheld,resolve};
})(typeof window!=="undefined"?window:globalThis);
