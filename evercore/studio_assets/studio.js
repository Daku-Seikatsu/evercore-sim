"use strict";
const $=id=>document.getElementById(id), token=document.querySelector('meta[name="studio-token"]').content;
let state=null, town=null, tab="agents", cursor=0, nextCursor=0, exhausted=true, requestSeq=0, busy=false;
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e};
const clear=e=>e.replaceChildren();
async function api(op,data={}){
  const r=await fetch("/api",{method:"POST",headers:{"Content-Type":"application/json","X-Studio-Token":token},body:JSON.stringify({op,...data})});
  const result=await r.json();if(!r.ok)throw Error(result.error||"Request failed");return result;
}
function problem(e){$("warning").textContent=e.message;$("generation-status").textContent=e.message}
function button(label,fn,cls){let b=node("button",label,cls);b.addEventListener("click",fn);return b}
function showDetail(title,lines,events=[]){
  const d=$("detail");clear(d);d.append(node("h2",title));
  lines.forEach(([k,v])=>{d.append(node("div",k+": "+String(v),"detail-line"))});
  events.forEach(e=>d.append(eventRow(e)));
}
function eventRow(e){let b=button("",()=>explain(e.id),"event");b.append(node("small",`DAY ${e.day} · #${e.id} · ${e.kind.replaceAll("_"," ")}`),node("span",e.summary));return b}
async function explain(id){try{const h=await api("explain",{id});showDetail("Event #"+id,[["Causal events",h.events.length],["Truncated",h.truncated]],h.events)}catch(e){problem(e)}}
function metrics(w){const el=$("stats");clear(el);for(const [label,value] of [["Population",w.population],["Settlements",w.towns.length],["History",w.events],["Active quests",(w.quests.open||0)+(w.quests.accepted||0)]]){let x=node("div",undefined,"metric");x.append(node("small",label),node("strong",value.toLocaleString()));el.append(x)}}
function drawMap(w,trade){
 const map=$("map"), canvas=$("routes"), ratio=window.devicePixelRatio||1, width=map.clientWidth,height=map.clientHeight;
 canvas.width=width*ratio;canvas.height=height*ratio;let ctx=canvas.getContext("2d");ctx.scale(ratio,ratio);ctx.clearRect(0,0,width,height);
 const count=w.towns.length,cols=Math.min(count,Math.max(2,Math.floor(width/112))),rows=Math.ceil(count/cols),positions=new Map();
 // Stable scenario-order schematic, not simulated coordinates.
 if(rows>4){map.style.height=(rows*98+40)+"px";if(height!==map.clientHeight){drawMap(w,trade);return}}
 else if(map.style.height){map.style.height="";if(height!==map.clientHeight){drawMap(w,trade);return}}
 w.towns.forEach((t,i)=>positions.set(t.id,{x:(i%cols+0.5)*width/cols,y:(Math.floor(i/cols)+0.5)*height/rows}));
 for(const r of (trade?.routes||[])){const a=positions.get(r.a),b=positions.get(r.b);ctx.strokeStyle=r.blocked?"#df8e7b":r.stance==="allied"?"#a7d791":"#d6b875";ctx.lineWidth=2;ctx.setLineDash(r.blocked?[5,5]:[]);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke()}
 const n=$("nodes");clear(n);
 for(const t of w.towns){const p=positions.get(t.id),b=button("",()=>selectTown(t.id),"node"+(t.id===town?" active":"")+(t.threat||t.shortage_event?" danger":""));b.style.left=p.x+"px";b.style.top=p.y+"px";b.append(node("strong",t.name),node("small",t.population+" residents · "+t.food+" food"));n.append(b)}
 const s=$("settlements");clear(s);
 for(const t of w.towns){const card=node("div",undefined,"town");card.append(node("strong",t.name),node("small",`${t.food} food · ${t.treasury} gold`),node("small",t.threat?"Road danger":t.drought?"Drought":t.shortage_event?"Food shortage":"Stable"));s.append(card)}
 for(const r of (trade?.routes||[])){const card=node("div",undefined,"town");card.append(node("strong",w.towns[r.a-1].name+" ↔ "+w.towns[r.b-1].name),node("small",r.stance+" · trust "+r.trust+" · "+(r.blocked?"blocked":"open")),node("small",r.volume+" units traded"));if(r.last_event)card.append(button("Route history",()=>explain(r.last_event)));s.append(card)}
}
function render(s){let initial=!state?.world; if(state?.world && s.world && state.revision===s.revision && state.speed===s.speed && state.error===s.error)return; state=s;$("connection").textContent=s.generating?"Generating":"Local · saved";$("creator").hidden=!!s.world;$("dashboard").hidden=!s.world;$("generate").disabled=s.generating;$("generation-status").textContent=s.generating?"Planning your world…":s.error;if(!s.world)return;let w=s.world;$("world-title").textContent=w.world;$("clock").textContent="Day "+w.day;$("warning").textContent=s.error;metrics(w);
 document.querySelectorAll("[data-speed]").forEach(b=>{b.classList.toggle("active",Number(b.dataset.speed)===s.speed);b.setAttribute("aria-pressed",String(Number(b.dataset.speed)===s.speed))});
 drawMap(w,s.trade);const events=$("events");clear(events);s.events.forEach(e=>events.append(eventRow(e)));
 const stories=$("stories");clear(stories);if(!s.chronicle.length)stories.append(node("p","Quest stories will appear after quests resolve."));s.chronicle.forEach(c=>{let x=node("div",undefined,"story");x.append(node("h3",c.title));c.events.slice(-3).forEach(e=>x.append(node("p",e.summary)));x.append(button("Trace outcome",()=>explain(c.events.at(-1).id)));stories.append(x)});
 if(s.plan){$("plan-panel").hidden=false;const x=$("plan-info");clear(x);x.append(node("p","Planner: "+s.plan.backend+" · "+(s.plan.model||"No model")),node("p",s.plan.lore));[...s.plan.warnings,...s.plan.not_simulated].forEach(v=>x.append(node("p",v)))}
 if(initial)loadPage();
}
async function poll(){if(busy)return;busy=true;try{render(await api("state"))}catch(e){$("connection").textContent="Disconnected";problem(e)}finally{busy=false}}
async function loadPage(){let seq=++requestSeq;try{let p=await api(tab,{after:cursor,town});if(seq!==requestSeq)return;nextCursor=p.next;exhausted=p.exhausted;$("next").disabled=exhausted;$("back").disabled=cursor===0;$("filter").textContent=town?state.world.towns.find(t=>t.id===town).name:"All settlements";$("inspect-title").textContent=tab==="agents"?"Inspect residents":"Inspect quests";$("agents-tab").classList.toggle("active",tab==="agents");$("quests-tab").classList.toggle("active",tab==="quests");const records=$("records");clear(records);if(!p.items.length)records.append(node("p","No matching records on this page."));for(const a of p.items){let b=button("",()=>inspect(a.id,tab),"record");b.append(node("strong",tab==="agents"?a.name+" · "+a.role:"Quest #"+a.id+" · "+a.kind),node("small",tab==="agents"?`${a.alive?a.action:"Deceased"} · age ${a.age} · health ${a.health} · energy ${a.energy}`:`${a.status} · reward ${a.reward} gold · day ${a.created}`));records.append(b)}}catch(e){problem(e)}}
async function inspect(id,kind){try{if(kind==="agents"){let r=await api("agent",{id}),a=r.agent;showDetail(a.name,[["Role",a.role],["Settlement",state.world.towns[a.town-1].name],["Age",a.age],["Action",a.action],["Alive",a.alive],["Health",a.health],["Energy",a.energy],["Gold",a.gold],["Courage",a.courage],["Skill",a.skill],["Reputation",a.reputation],["Relationships",Object.entries(a.relations).map(([i,v])=>"#"+i+" affinity "+v).join(", ")||"None"],["Parents",a.parents.join(", ")||"None"]],r.memories)}else{let r=await api("quest",{id}),q=r.quest;showDetail("Quest #"+q.id,[["Kind",q.kind],["Status",q.status],["Reward",q.reward],["Assigned NPC",q.agent||"Unassigned"],["Deadline",q.deadline]],r.history.events)}}catch(e){problem(e)}}
function selectTown(id){town=id;cursor=0;drawMap(state.world,state.trade);loadPage()}
$("all-towns").onclick=()=>selectTown(null);$("agents-tab").onclick=()=>{tab="agents";cursor=0;loadPage()};$("quests-tab").onclick=()=>{tab="quests";cursor=0;loadPage()};$("back").onclick=()=>{cursor=0;loadPage()};$("next").onclick=()=>{if(!exhausted){cursor=nextCursor;loadPage()}};
document.querySelectorAll("[data-speed]").forEach(b=>b.onclick=async()=>{try{render(await api("speed",{speed:Number(b.dataset.speed)}));loadPage()}catch(e){problem(e)}});
$("step").onclick=async()=>{try{render(await api("step",{days:1}));loadPage()}catch(e){problem(e)}};
$("generate").onclick=async()=>{try{$("generate").disabled=true;await api("generate",{prompt:$("prompt").value,backend:$("backend").value,model:$("model").value,seed:Number($("seed").value),trade:$("trade").checked});await poll()}catch(e){problem(e);$("generate").disabled=false}};
window.addEventListener("resize",()=>{if(state?.world)drawMap(state.world,state.trade)});poll();setInterval(poll,1000);setInterval(()=>{if(state?.world&&state.speed)loadPage()},3000);
