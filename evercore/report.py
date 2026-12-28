"""Export an offline, dependency-free HTML inspector (no network or telemetry)."""
from dataclasses import asdict
import json
from pathlib import Path

_TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Evercore / World Inspector</title><style>
:root{color-scheme:dark;--bg:#0e1513;--card:#17221e;--line:#30423a;--ink:#edf4eb;--muted:#9db5a6;--accent:#a8dc9c;--gold:#d6b77b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 system-ui,sans-serif;overflow-wrap:anywhere}main{max-width:1180px;margin:auto;padding:30px 24px 80px}
header{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);padding-bottom:18px}header b{letter-spacing:.16em;color:var(--accent)}header span,small,.muted{color:var(--muted)}h1{font-size:clamp(32px,6vw,62px);letter-spacing:-.055em;line-height:1.07;margin:27px 0 9px}h2{font-size:20px;letter-spacing:-.02em;margin:34px 0 12px}p{margin:0 0 12px}.stats,.towns{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:10px;margin:24px 0}.panel,.metric,.town{border:1px solid var(--line);border-radius:13px;background:var(--card);padding:18px}.metric strong{font-size:30px;display:block;line-height:1.2}.metric small{display:block}.town h3{margin:0 0 10px}.bar{height:7px;background:#293b32;border-radius:5px;overflow:hidden;margin:7px 0 10px}.bar span{height:100%;background:var(--accent);display:block}.town p{margin:4px 0}.split{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:18px}.event{width:100%;text-align:left;background:transparent;color:inherit;border:0;border-bottom:1px solid var(--line);padding:12px 6px;cursor:pointer;font:inherit}.event:hover,.event:focus-visible{background:#23352a}.event strong{display:block}.event small{display:block;color:var(--gold)}.controls{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}input,select{border:1px solid var(--line);border-radius:8px;padding:9px;background:var(--bg);color:var(--ink);font:inherit;min-width:0}input{flex:1}button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--accent)}.chain{border-left:2px solid var(--accent);padding:4px 0 4px 12px;margin:12px 0}.tag{color:var(--gold)}.scroll{max-height:620px;overflow:auto}footer{border-top:1px solid var(--line);padding-top:18px;margin-top:35px;color:var(--muted)}@media(max-width:760px){.split{grid-template-columns:minmax(0,1fr)}main{padding:18px}.scroll{max-height:420px}}
</style></head><body><main>
<header><b>EVERCORE / INSPECTOR</b><span>Local snapshot · v0.3</span></header>
<h1 id="world"></h1><p class="muted" id="subtitle"></p><section class="stats" id="stats" aria-label="World metrics"></section>
<h2>Settlements</h2><section class="towns" id="towns"></section>
<div class="split"><section><h2>World chronicle</h2><div class="panel"><div class="controls"><input id="search" aria-label="Search events" placeholder="Search events…"><select id="kind" aria-label="Event type"><option value="">All events</option></select></div><div id="events" class="scroll"></div></div></section>
<section><h2>Causal inspector</h2><div class="panel" id="detail" aria-live="polite"><p class="muted">Select an event to trace its causes.</p></div><h2>Resolved story arcs</h2><div class="panel scroll" id="stories"></div></section></div>
<footer>Generated from simulation records, not an authored script. All times are in-world days. This export contains a bounded recent history and selected causal ancestors.</footer></main>
<script id="data" type="application/json">__DATA__</script><script>
"use strict";const data=JSON.parse(document.getElementById("data").textContent), s=data.summary, byId=new Map(data.events.map(e=>[e.id,e]));
const $=id=>document.getElementById(id), node=(tag,text,cl)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cl)n.className=cl;return n};
$("world").textContent=s.world;$("subtitle").textContent="Day "+s.day.toLocaleString()+" · seed "+s.seed+" · "+data.recent.length+" recent events";
for(const [label,val] of [["Living residents",s.population],["Recorded events",s.events],["Completed quests",s.quests.completed||0],["Historical characters",s.historical_agents]]){const div=node("div",undefined,"metric");div.append(node("strong",val.toLocaleString()),node("small",label));$("stats").append(div)}
for(const t of s.towns){const div=node("article",undefined,"town");div.append(node("h3",t.name),node("p",t.population+" residents · "+t.treasury+" gold","muted"),node("p",t.food+" food · "+(t.population?(t.food/t.population).toFixed(1):"—")+" days of reserves"));const b=node("div",undefined,"bar"),span=node("span");span.style.width=Math.min(100,t.food/Math.max(1,t.population*20)*100)+"%";b.append(span);div.append(b,node("p",[t.drought?"Drought "+t.drought+" days":"Normal weather",t.threat?"Road danger "+t.threat:"Roads clear"].join(" · "),t.threat||t.drought?"tag":"muted"));$("towns").append(div)}
const show=e=>{const d=$("detail");d.replaceChildren(node("h3",e.summary),node("p","Event #"+e.id+" · day "+e.day+" · "+e.kind,"muted"));const found=new Map(),queue=[e.id];while(queue.length&&found.size<100){const id=queue.pop();if(found.has(id))continue;const entry=byId.get(id);found.set(id,entry);if(entry)queue.push(...entry.causes)}for(const [id,entry] of [...found].sort((a,b)=>a[0]-b[0])){const row=node("div",undefined,"chain");row.append(node("small","#"+id+(entry?" · Day "+entry.day:" · omitted from export")),node("p",entry?entry.summary:"See the full local history with evercore explain."));d.append(row)}};
const button=(event)=>{const b=node("button",undefined,"event");b.type="button";b.append(node("small","Day "+event.day+" · #"+event.id+" · "+event.kind),node("strong",event.summary));b.addEventListener("click",()=>show(event));return b};
for(const kind of [...new Set(data.recent.map(e=>e.kind))].sort()){$("kind").append(new Option(kind,kind))}
const render=()=>{const q=$("search").value.toLowerCase(),kind=$("kind").value,filtered=data.recent.filter(e=>(!kind||kind===e.kind)&&e.summary.toLowerCase().includes(q));$("events").replaceChildren(...filtered.slice().reverse().map(button));if(!filtered.length)$("events").append(node("p","No matching events.","muted"))};
$("search").addEventListener("input",render);$("kind").addEventListener("change",render);render();
for(const story of data.stories){const b=node("button",story.title,"event");b.type="button";b.addEventListener("click",()=>show(byId.get(story.outcome)));$("stories").append(b)}if(!data.stories.length)$("stories").append(node("p","No resolved quests yet.","muted"));if(data.recent.length)show(data.recent[data.recent.length-1]);
</script></body></html>"""

def write_report(world, path):
    recent=world.events[-250:]
    ids={e.id for e in recent}
    stories=[]
    # Add bounded ancestors of recent events as well as resolved story arcs.
    for e in recent:
        ids.update(x["id"] for x in world.explain(e.id,100)["events"])
    for arc in world.chronicle(12):
        ids.update(e["id"] for e in arc["events"])
        stories.append({"title":arc["title"],"outcome":world.quests[arc["quest"]].outcome})
    data={"summary":world.summary(),"recent":[asdict(e) for e in recent],
          "events":[asdict(world.events[i-1]) for i in sorted(ids)],"stories":stories}
    # JSON is a script data island: escape HTML delimiters to prevent breakout.
    payload=json.dumps(data,ensure_ascii=True).replace("&","\\u0026").replace("<","\\u003c").replace(">","\\u003e")
    with Path(path).open("x",encoding="utf-8") as f:
        f.write(_TEMPLATE.replace("__DATA__",payload))
