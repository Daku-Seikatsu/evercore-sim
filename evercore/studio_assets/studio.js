"use strict";
const $=id=>document.getElementById(id), token=document.querySelector('meta[name="studio-token"]').content;
let zoom=1,panX=0,panY=0,trackedId=null,drawnMarkers=[],drag=null;
let state=null, town=null, tab="agents", cursor=0, nextCursor=0, exhausted=true, requestSeq=0, busy=false;
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e};
const clear=e=>e.replaceChildren();
// Keep keyboard selection stable across asynchronous DOM updates.
function focusSnapshot(region){
 const active=document.activeElement;
 if(!region.contains(active)||active===region)return null;
 return {key:active.dataset.focusKey||null};
}
function restoreFocus(region,saved,fallback=region){
 if(!saved)return;
 const target=saved.key&&Array.from(region.querySelectorAll("[data-focus-key]")).find(e=>e.dataset.focusKey===saved.key&&!e.disabled);
 (target||fallback).focus({preventScroll:true});
}
function keyed(el,key){el.dataset.focusKey=String(key);return el}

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
function eventRow(e){let b=keyed(button("",()=>explain(e.id),"event"),"event-"+e.id);b.append(node("small",`DAY ${e.day} · #${e.id} · ${e.kind.replaceAll("_"," ")}`),node("span",e.summary));return b}
async function explain(id){try{const h=await api("explain",{id});showDetail("Event #"+id,[["Causal events",h.events.length],["Truncated",h.truncated]],h.events)}catch(e){problem(e)}}
function metrics(w){const el=$("stats");clear(el);for(const [label,value] of [["Population",w.population],["Settlements",w.towns.length],["History",w.events],["Active quests",(w.quests.open||0)+(w.quests.accepted||0)]]){let x=node("div",undefined,"metric");x.append(node("small",label),node("strong",value.toLocaleString()));el.append(x)}}
function drawGeography(w,g,trade){
 const map=$("map"),canvas=$("routes");map.classList.add("geo");map.style.height="";
 const width=map.clientWidth,height=map.clientHeight,ratio=window.devicePixelRatio||1;
 canvas.width=width*ratio;canvas.height=height*ratio;
 const ctx=canvas.getContext("2d");ctx.scale(ratio,ratio);ctx.fillStyle="#14251e";ctx.fillRect(0,0,width,height);
 const unit=Math.min(width/g.width,height/g.height)*zoom;
 const tracked=trackedId?(state.tracked?.id===trackedId?state.tracked:g.agents.find(a=>a.id===trackedId)):null;
 if(trackedId&&tracked){panX=(g.width/2-tracked.x-.5)*unit;panY=(g.height/2-tracked.y-.5)*unit}
 const ox=(width-g.width*unit)/2+panX,oy=(height-g.height*unit)/2+panY;
 const point=(x,y)=>[ox+(x+.5)*unit,oy+(y+.5)*unit];
 const colors={".":"#819b59",f:"#416a42",h:"#af9b71","~":"#3c809b"};
 for(let y=0;y<g.height;y++)for(let x=0;x<g.width;x++){ctx.fillStyle=colors[g.terrain[y][x]];ctx.fillRect(ox+x*unit,oy+y*unit,Math.ceil(unit+.3),Math.ceil(unit+.3))}
 for(const r of g.roads){
  const relation=trade?.routes.find(v=>v.a===r.a&&v.b===r.b);
  ctx.strokeStyle=relation?.blocked?"#c55c44":relation?.stance==="allied"?"#d4efad":"#e6cf9f";ctx.lineWidth=Math.max(1,unit*.16);ctx.setLineDash(relation?.blocked?[4,4]:[]);
  ctx.beginPath();r.path.forEach(([x,y],i)=>{const p=point(x,y);i?ctx.lineTo(...p):ctx.moveTo(...p)});ctx.stroke()
 }
 ctx.setLineDash([]);
 for(const v of g.sites){const [x,y]=point(v.x,v.y);ctx.fillStyle=v.event?"#e5c676":"#b6c5b5";ctx.fillRect(x-3,y-3,6,6)}
 const layers=$("nodes"),focus=focusSnapshot(layers);clear(layers);
 for(const t of g.towns){const [x,y]=point(t.x,t.y),townData=w.towns[t.id-1];
  ctx.fillStyle="#d6b77b";for(const [tx,ty] of t.footprint){const [fx,fy]=point(tx,ty);ctx.fillRect(fx-unit*.32,fy-unit*.32,unit*.64,unit*.64)}
  ctx.fillStyle="#dabc77";ctx.beginPath();ctx.arc(x,y,Math.max(4,Math.min(unit*2,Math.sqrt(t.size)*unit*.35)),0,Math.PI*2);ctx.fill();
  if(x<0||y<0||x>width||y>height)continue;
  const b=keyed(button("",()=>selectTown(t.id),"node"+(t.id===town?" active":"")),"town-"+t.id);b.setAttribute("aria-pressed",String(t.id===town));b.style.left=x+"px";b.style.top=y+"px";b.append(node("strong",townData.name),node("small",townData.population+" residents"));layers.append(b)
 }
 restoreFocus(layers,focus,$("all-towns"));
 drawnMarkers=[];const dots=[...g.agents];if(tracked&&!dots.some(a=>a.id===tracked.id))dots.push(tracked);
 for(const a of dots){const [x,y]=point(a.x,a.y);if(x<0||y<0||x>width||y>height)continue;drawnMarkers.push({id:a.id,x,y});
  ctx.fillStyle=a.activity.startsWith("player")?"#ffed51":a.id===trackedId?"#ffffff":a.activity==="caravan"?"#ffd166":a.activity==="quest travel"?"#f2a0a0":a.activity==="exploring"?"#9ee9ff":"#1c3020";
  ctx.beginPath();ctx.arc(x,y,a.id===trackedId||a.activity.startsWith("player")?5:Math.max(1.6,Math.min(3,unit*.16)),0,Math.PI*2);ctx.fill();
  if(a.id===trackedId){ctx.strokeStyle="#ffffff";ctx.lineWidth=1;ctx.beginPath();ctx.arc(x,y,8,0,Math.PI*2);ctx.stroke()}
 }
 $("tracking").textContent=trackedId?(tracked?tracked.name+" · "+tracked.activity:"Tracked NPC unavailable"):`${g.agents.length} NPC markers · ${g.cargo} food in transit`;
}
function drawMap(w,trade){
 const geo=state?.geography;$("geo-controls").hidden=!geo;$("terrain-legend").hidden=!geo;
 $("map-caption").textContent=geo?"Seeded terrain · live NPC and caravan positions":"Settlement network · schematic";
 if(geo){drawGeography(w,geo,trade);renderSettlements(w,trade);return}
 $("map").classList.remove("geo");
 const map=$("map"), canvas=$("routes"), ratio=window.devicePixelRatio||1, width=map.clientWidth,height=map.clientHeight;
 canvas.width=width*ratio;canvas.height=height*ratio;let ctx=canvas.getContext("2d");ctx.scale(ratio,ratio);ctx.clearRect(0,0,width,height);
 const count=w.towns.length,cols=Math.min(count,Math.max(2,Math.floor(width/112))),rows=Math.ceil(count/cols),positions=new Map();
 // Stable scenario-order schematic, not simulated coordinates.
 if(rows>4){map.style.height=(rows*98+40)+"px";if(height!==map.clientHeight){drawMap(w,trade);return}}
 else if(map.style.height){map.style.height="";if(height!==map.clientHeight){drawMap(w,trade);return}}
 w.towns.forEach((t,i)=>positions.set(t.id,{x:(i%cols+0.5)*width/cols,y:(Math.floor(i/cols)+0.5)*height/rows}));
 for(const r of (trade?.routes||[])){const a=positions.get(r.a),b=positions.get(r.b);ctx.strokeStyle=r.blocked?"#df8e7b":r.stance==="allied"?"#a7d791":"#d6b875";ctx.lineWidth=2;ctx.setLineDash(r.blocked?[5,5]:[]);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke()}
 const n=$("nodes"),focus=focusSnapshot(n);clear(n);
 for(const t of w.towns){const p=positions.get(t.id),b=keyed(button("",()=>selectTown(t.id),"node"+(t.id===town?" active":"")+(t.threat||t.shortage_event?" danger":"")),"town-"+t.id);b.setAttribute("aria-pressed",String(t.id===town));b.style.left=p.x+"px";b.style.top=p.y+"px";b.append(node("strong",t.name),node("small",t.population+" residents · "+t.food+" food"));n.append(b)}
 restoreFocus(n,focus,$("all-towns"));
 renderSettlements(w,trade);
}
function renderSettlements(w,trade){
 const s=$("settlements");clear(s);
 for(const t of w.towns){const card=node("div",undefined,"town");card.append(node("strong",t.name+(t.sector?" · "+t.sector:"")),node("small",`${t.food} food · ${t.treasury} gold`),node("small",t.threat?"Road danger":t.drought?"Drought":t.shortage_event?"Food shortage":"Stable"));s.append(card)}
 for(const r of (trade?.routes||[])){const card=node("div",undefined,"town");card.append(node("strong",w.towns[r.a-1].name+" ↔ "+w.towns[r.b-1].name),node("small",r.stance+" · trust "+r.trust+" · "+(r.blocked?"blocked":"open")),node("small",r.volume+" units traded"));if(r.last_event)card.append(button("Route history",()=>explain(r.last_event)));s.append(card)}
}
function renderSociety(s){
 const panel=$("society-panel");panel.hidden=!s.society;if(!s.society)return;
 const towns=$("society-towns"),events=$("society-events");clear(towns);clear(events);
 for(const t of s.society.settlements){
  const town=s.world.towns[t.town-1],card=node("div",undefined,"town");card.append(node("strong",town.name),node("small",t.households+" active adult households"));
  if(t.council){card.append(node("small","Steward: "+t.leader_name),node("small","Policy: "+t.council.policy+" · "+t.council.votes+"/"+t.council.electorate+" votes"),button("Election history",()=>explain(t.council.election)),button("Policy history",()=>explain(t.council.policy_event)))}
  else card.append(node("small","No elected steward yet"));
  for(const [goal,count] of Object.entries(t.goals).sort((a,b)=>b[1]-a[1]))card.append(node("small",goal.replaceAll("_"," ")+": "+count));
  towns.append(card)
 }
 if(!s.society.events.length)events.append(node("p","Society events will appear after the simulation advances."));
 s.society.events.forEach(e=>events.append(eventRow(e)))
}
async function playerAction(command){
 try{render(await api("adventure_action",{revision:state.revision,command}));}catch(e){problem(e)}
}
function renderAdventure(s){
 const panel=$("adventure-panel"),el=$("adventure-controls");panel.hidden=!s.adventure?.enabled;if(panel.hidden)return;
 const focus=focusSnapshot(el),residentInput=el.querySelector('[data-focus-key="resident"]'),travelInput=el.querySelector('[data-focus-key="destination"]');
 const residentValue=residentInput?.value??"1",destinationValue=travelInput?.value;
 clear(el);
 const p=s.adventure.player;
 if(!p){let id=keyed(node("input"),"resident");id.type="number";id.min="1";id.value=residentValue;id.setAttribute("aria-label","Resident ID");
 el.append(node("p","Inspect a resident to find their ID, then join as an available adult. The world continues when nobody joins."),id,keyed(button("Join resident",()=>playerAction({action:"join",actor:Number(id.value)})),"join"));restoreFocus(el,focus);return}
 const place=s.world.towns.find(t=>t.id===p.location);
 el.append(node("h3",p.name+" · "+(p.alive?place.name:"Deceased")),node("p",`HP ${p.health} · Energy ${p.energy} · Gold ${p.gold} · Reputation ${p.reputation}`),
 node("p",Object.entries(p.inventory).map(([k,v])=>k+": "+v+(p.equipped[k]?" (equipped)":"")).join(" · ")));
 const row=node("div",undefined,"adventure-actions");el.append(row);
 const add=(label,command)=>{let b=keyed(button(label,()=>playerAction(command)),JSON.stringify(command));b.disabled=!p.can_act;row.append(b)};
 if(p.journey)el.append(node("p","Journey: "+p.journey.kind+" · advance days to arrive."));
 if(p.quest)el.append(node("p","Quest #"+p.quest+" underway. Advance time to resolve."));
 if(p.alive&&!p.can_act&&!p.quest&&!p.journey)el.append(node("p","Action spent today. Advance one day."));
 if(p.event)el.append(button("Trace last consequence",()=>explain(p.event)));
 let dest=keyed(node("select"),"destination");dest.setAttribute("aria-label","Travel destination");for(const t of s.world.towns.filter(t=>t.id!==p.location)){let o=node("option",t.name);o.value=t.id;dest.append(o)}
 if(Array.from(dest.options).some(o=>o.value===destinationValue))dest.value=destinationValue;
 row.append(dest);let travel=keyed(button("Travel",()=>playerAction({action:"travel",town:Number(dest.value)})),"travel");travel.disabled=!p.can_act;row.append(travel);
 add("Explore",{action:"explore"});add("Fight road threat",{action:"fight"});add("Rest",{action:"rest"});
 for(const [item,cost] of [["ration",2],["blade",35],["armor",30]])add("Buy "+item+" ("+cost+"g)",{action:"buy",item});
 for(const item of ["blade","armor"])add((p.equipped[item]?"Unequip ":"Equip ")+item,{action:"equip",item});add("Use ration",{action:"use",item:"ration"});
 for(const quest of p.available)add("Claim quest #"+quest,{action:"claim",quest});
 restoreFocus(el,focus);
}
let narrativeBusy=false, narrativeSeq=0;
async function refreshNarratives(){
 const seq=++narrativeSeq;
 try{
  const [arcs,rumors]=await Promise.all([api("arcs",{limit:8}),api("rumors",{limit:8})]);
  if(seq!==narrativeSeq)return;
  const a=$("arc-list"),r=$("rumor-list");clear(a);clear(r);
  a.append(node("small","As of day "+arcs.day+(arcs.partial?" · limited history":"")));
  if(!arcs.arcs.length)a.append(node("p","No quest arcs yet. Advance time."));
  for(const arc of arcs.arcs){
   const item=node("div",undefined,"story");item.append(node("strong",arc.title+" · "+arc.status),node("p",arc.quests.map(q=>"#"+q.id+" "+q.status).join(" → ")),button("Read story",()=>askNarrator("narrate_arc",{arc:arc.id})),button("Trace origin",()=>explain(arc.id)));for(const parent of arc.parent_arcs)item.append(button("Linked origin #"+parent,()=>explain(parent)));a.append(item);
  }
  if(!rumors.reports.length)r.append(node("p","No recent public reports."));
  for(const x of rumors.reports)r.append(eventRow({id:x.event,day:x.day,kind:"public report",summary:x.text}));
 }catch(e){problem(e)}
}
async function askNarrator(op,fields){
 if(narrativeBusy)return;
 narrativeBusy=true;$("talk-npc").disabled=true;
 const el=$("narrative-result");clear(el);el.append(node("p","Preparing grounded narrative…"));
 try{
  let reply=await api(op,{...fields,backend:$("narrator-backend").value,model:$("narrator-model").value});
  for(let i=0;i<120&&reply.status==="pending";i++){await new Promise(r=>setTimeout(r,500));reply=await api("narration_result",{id:reply.id})}
  clear(el);
  if(reply.status!=="ready"){el.append(node("p",reply.error||"Narration is still pending; try again."));return}
  const v=reply.result;
  el.append(node("h3",v.speaker||"Story"),node("small","Day "+v.day+" · "+v.backend+" · "+v.tone+(reply.revision!==state.revision?" · historical snapshot":"")),node("p",v.text));
  if(v.warning)el.append(node("p",v.warning));
  for(const f of v.evidence){const b=node("div",undefined,"detail-line");b.append(node("small",f.scope));if(f.event)b.append(button("Event #"+f.event,()=>explain(f.event)));else b.append(node("span"," · snapshot fact"));el.append(b)}
 }catch(e){clear(el);el.append(node("p",e.message))}
 finally{narrativeBusy=false;$("talk-npc").disabled=false}
}
$("refresh-narrative").onclick=refreshNarratives;
$("talk-npc").onclick=()=>askNarrator("dialogue",{actor:Number($("speaker-id").value),topic:$("dialogue-topic").value,question:$("dialogue-question").value});
function render(s){let initial=!state?.world; if(state?.world && s.world && state.revision===s.revision && state.speed===s.speed && state.error===s.error){state=s;if(trackedId)drawMap(s.world,s.trade);return;} state=s;$("connection").textContent=s.generating?"Generating":"Local · saved";$("creator").hidden=!!s.world;$("dashboard").hidden=!s.world;$("generate").disabled=s.generating;$("generation-status").textContent=s.generating?"Planning your world…":s.error;if(!s.world)return;let w=s.world;$("world-title").textContent=w.world;$("clock").textContent="Day "+w.day;$("warning").textContent=s.error;metrics(w);const sp=$("systems-panel"),sd=$("systems-details");sp.hidden=!s.systems?.enabled;clear(sd);if(s.systems?.enabled){for(const [id,stock] of Object.entries(s.systems.stock)){let x=node("div",undefined,"town");x.append(node("strong",w.towns[Number(id)-1].name));for(const [k,v] of Object.entries(stock))x.append(node("small",k.replaceAll("_"," ")+": "+v));sd.append(x)}if(s.systems.politics){for(const [id,faction] of Object.entries(s.systems.politics.membership))sd.append(node("p",w.towns[Number(id)-1].name+" · "+(faction||"Independent")));for(const pair of s.systems.politics.treaties)sd.append(node("p","Treaty: "+pair.join(" / ")))}for(const o of s.systems.definition.objectives)sd.append(node("p",o.title+" · "+(o.outcome||"milestone")+" · "+(s.systems.completed[o.key]?"achieved":"in progress")));if(s.systems.outcome?.status!=="ongoing"&&s.systems.outcome)sd.append(node("p","Scenario outcome: "+s.systems.outcome.status+(s.systems.definition.stop_on_outcome?" (simulation ended)":" (simulation continues)")))}const mechanics=$("scenario-mechanics"),templates=$("scenario-challenges");mechanics.hidden=!w.challenge_templates?.length;clear(templates);for(const c of w.challenge_templates||[])templates.append(node("div",c.title+" · "+c.trigger.replaceAll("_"," ")+" · every "+c.interval+" days when eligible · "+c.approach+" check · "+c.reward+"g","detail-line"));
 document.querySelectorAll("[data-speed]").forEach(b=>{b.classList.toggle("active",Number(b.dataset.speed)===s.speed);b.setAttribute("aria-pressed",String(Number(b.dataset.speed)===s.speed))});
 drawMap(w,s.trade);renderSociety(s);renderAdventure(s);const events=$("events"),eventFocus=focusSnapshot(events);clear(events);s.events.forEach(e=>events.append(eventRow(e)));restoreFocus(events,eventFocus);
 const stories=$("stories");clear(stories);if(!s.chronicle.length)stories.append(node("p","Quest stories will appear after quests resolve."));s.chronicle.forEach(c=>{let x=node("div",undefined,"story");x.append(node("h3",c.title));c.events.slice(-3).forEach(e=>x.append(node("p",e.summary)));x.append(button("Trace outcome",()=>explain(c.events.at(-1).id)));stories.append(x)});
 if(s.plan){$("plan-panel").hidden=false;const x=$("plan-info");clear(x);x.append(node("p","Planner: "+s.plan.backend+" · "+(s.plan.model||"No model")),node("p",s.plan.lore));[...s.plan.warnings,...s.plan.not_simulated].forEach(v=>x.append(node("p",v)))}
 if(initial){$("world-title").focus();loadPage();refreshNarratives()}
}
async function poll(){if(busy)return;busy=true;try{render(await api("state",trackedId?{track:trackedId}:{}))}catch(e){$("connection").textContent="Disconnected";problem(e)}finally{busy=false}}
async function loadPage(){let seq=++requestSeq;try{let p=await api(tab,{after:cursor,town});if(seq!==requestSeq)return;nextCursor=p.next;exhausted=p.exhausted;$("next").disabled=exhausted;$("back").disabled=cursor===0;$("filter").textContent=town?state.world.towns.find(t=>t.id===town).name:"All settlements";$("inspect-title").textContent=tab==="agents"?"Inspect residents":"Inspect quests";$("agents-tab").classList.toggle("active",tab==="agents");$("quests-tab").classList.toggle("active",tab==="quests");$("agents-tab").setAttribute("aria-pressed",String(tab==="agents"));$("quests-tab").setAttribute("aria-pressed",String(tab==="quests"));const records=$("records"),focus=focusSnapshot(records);clear(records);if(!p.items.length)records.append(node("p","No matching records on this page."));for(const a of p.items){let b=keyed(button("",()=>inspect(a.id,tab),"record"),tab+"-"+a.id);b.append(node("strong",tab==="agents"?a.name+" · "+a.role:"Quest #"+a.id+" · "+(state.world.challenge_templates?.find(c=>"activity_"+c.key===a.kind)?.title||a.kind)),node("small",tab==="agents"?`${a.alive?a.action:"Deceased"} · age ${a.age} · health ${a.health} · energy ${a.energy}`:`${a.status} · reward ${a.reward} gold · day ${a.created}`));records.append(b)}restoreFocus(records,focus,$(tab+"-tab"))}catch(e){problem(e)}}
async function inspect(id,kind){try{if(kind==="agents"){let r=await api("agent",{id}),a=r.agent;$("speaker-id").value=id;showDetail(a.name,[["Role",a.role+(a.specialty?" · "+a.specialty:"")],["Settlement",state.world.towns[a.town-1].name],["Age",a.age],["Action",a.action],["Alive",a.alive],["Health",a.health],["Energy",a.energy],["Gold",a.gold],["Courage",a.courage],["Skill",a.skill],["Reputation",a.reputation],["Relationships",Object.entries(a.relations).map(([i,v])=>"#"+i+" affinity "+v).join(", ")||"None"],["Parents",a.parents.join(", ")||"None"]],r.memories);if(r.society){const d=$("detail"),p=r.society;d.append(node("h2","Motivation & family"),node("div","Ambition: "+p.ambition),node("div","Current goal: "+p.goal.replaceAll("_"," ")),node("div","Household: "+(p.household||"Independent")),node("div","Children: "+p.child_count));if(p.partner)d.append(button("Inspect partner #"+p.partner,()=>inspect(p.partner,"agents")));for(const i of p.children.slice(0,12))d.append(button("Child #"+i,()=>inspect(i,"agents")));for(const i of p.parents)d.append(button("Parent #"+i,()=>inspect(i,"agents")))}if(r.position){$("detail").append(button("Track on map",()=>{trackedId=id;state.tracked=r.position;drawMap(state.world,state.trade)}))}}else{let r=await api("quest",{id}),q=r.quest;showDetail("Quest #"+q.id,[["Kind",state.world.challenge_templates?.find(c=>"activity_"+c.key===q.kind)?.title||q.kind],["Status",q.status],["Reward",q.reward],["Assigned NPC",q.agent||"Unassigned"],["Deadline",q.deadline]],r.history.events)}}catch(e){problem(e)}}
function selectTown(id){town=id;cursor=0;drawMap(state.world,state.trade);loadPage()}
$("all-towns").onclick=()=>selectTown(null);$("agents-tab").onclick=()=>{tab="agents";cursor=0;loadPage()};$("quests-tab").onclick=()=>{tab="quests";cursor=0;loadPage()};$("back").onclick=()=>{cursor=0;loadPage()};$("next").onclick=()=>{if(!exhausted){cursor=nextCursor;loadPage()}};
document.querySelectorAll("[data-speed]").forEach(b=>b.onclick=async()=>{try{render(await api("speed",{speed:Number(b.dataset.speed)}));loadPage()}catch(e){problem(e)}});
$("step").onclick=async()=>{try{render(await api("step",{days:1}));loadPage()}catch(e){problem(e)}};
$("generate").onclick=async()=>{try{$("generate").disabled=true;await api("generate",{prompt:$("prompt").value,backend:$("backend").value,model:$("model").value,seed:Number($("seed").value),trade:$("trade").checked,spatial:$("spatial").checked,society:$("society").checked,adventure:$("adventure").checked,systems:$("systems").checked});await poll()}catch(e){problem(e);$("generate").disabled=false}};
function redraw(){if(state?.world)drawMap(state.world,state.trade)}
function pan(dx,dy){trackedId=null;panX+=dx;panY+=dy;redraw()}
$("zoom-in").onclick=()=>{zoom=Math.min(4,zoom*1.25);redraw()};$("zoom-out").onclick=()=>{zoom=Math.max(.75,zoom/1.25);redraw()};
$("pan-left").onclick=()=>pan(80,0);$("pan-right").onclick=()=>pan(-80,0);$("pan-up").onclick=()=>pan(0,80);$("pan-down").onclick=()=>pan(0,-80);
$("reset-map").onclick=()=>{trackedId=null;zoom=1;panX=panY=0;redraw()};$("untrack").onclick=()=>{trackedId=null;redraw()};
const canvas=$("routes");
canvas.addEventListener("pointerdown",e=>{if(!state?.geography)return;drag={x:e.clientX,y:e.clientY,px:panX,py:panY,moved:false};canvas.setPointerCapture(e.pointerId)});
canvas.addEventListener("pointermove",e=>{if(!drag)return;let dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>5){drag.moved=true;trackedId=null;panX=drag.px+dx;panY=drag.py+dy;redraw()}});
canvas.addEventListener("pointerup",e=>{if(!drag)return;if(!drag.moved){const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;const near=drawnMarkers.map(a=>({...a,d:Math.hypot(a.x-x,a.y-y)})).sort((a,b)=>a.d-b.d)[0];if(near&&near.d<9)inspect(near.id,"agents")}drag=null});
canvas.addEventListener("pointercancel",()=>{drag=null});canvas.addEventListener("wheel",e=>{if(!state?.geography)return;e.preventDefault();zoom=Math.max(.75,Math.min(4,zoom*(e.deltaY<0?1.15:.87)));redraw()},{passive:false});
window.addEventListener("resize",()=>{if(state?.world)drawMap(state.world,state.trade)});poll();setInterval(poll,1000);setInterval(()=>{if(state?.world&&state.speed)loadPage()},3000);

async function authoredScenario(op){
 const status=$("scenario-status");try{
  if(op==="scenario_example"){$("authored-scenario").value=JSON.stringify(await api(op),null,2);status.textContent="Example loaded";return}
  if(!$("scenario-form").hidden&&[...$("scenario-form").querySelectorAll("input,select")].some(el=>!el.reportValidity()))throw Error("Correct invalid editor fields first");
  const scenario=JSON.parse($("authored-scenario").value);
  const data=op==="create_scenario"?{scenario,seed:Number($("seed").value)}:{scenario};
  const result=await api(op,data);
  status.textContent=op==="validate_scenario"?"Valid scenario":"World created";
  if(op==="create_scenario")render(result);
 }catch(e){status.textContent=e.message}
}
$("scenario-example").onclick=()=>authoredScenario("scenario_example");
$("scenario-validate").onclick=()=>authoredScenario("validate_scenario");
$("scenario-create").onclick=()=>authoredScenario("create_scenario");
$("export-scenario").onclick=async()=>{try{$("exported-scenario").value=JSON.stringify(await api("scenario"),null,2)}catch(e){problem(e)}};

/* The JSON remains the source of truth; server validation is authoritative.
   Never interpolate author data into HTML. */
const authorJSON=$("authored-scenario"), authorForm=$("scenario-form");
let authorDraft=null;
const authorFields={
 towns:{name:"text",population:"number",fertility:"number",treasury:"number",food_days:"number"},
 resources:{key:"text",title:"text",initial:"number",capacity:"number"},
 jobs:{key:"text",title:"text",role:["farmer","merchant","guard","adventurer","artisan"],output:"text",rate:"number",input:"text",cost:"number"},
 factions:{key:"text",title:"text",seat:"number",members:"ids",levy_resource:"text",levy:"number",interval:"number",reserve:"number",aid:"number"},
 objectives:{key:"text",title:"text",resource:"text",threshold:"number",town:"number",comparison:["at_least","at_most"],metric:["resource","population","treasury","day"],outcome:["milestone","victory","defeat"]}
};
const authorLimits={towns:32,resources:12,jobs:12,factions:8,objectives:8};
function authorDefault(kind,id){
 const resource=authorDraft.systems?.resources?.[0]?.key||"materials";
 return {
  towns:{name:"Settlement "+id,population:20,fertility:100,treasury:1500,food_days:6},
  resources:{key:"resource_"+id,title:"Resource "+id,initial:50,capacity:10000},
  jobs:{key:"job_"+id,title:"Recipe "+id,role:"artisan",output:resource,rate:1,input:"",cost:0},
  factions:{key:"faction_"+id,title:"Faction "+id,seat:1,members:[1],levy_resource:"",levy:0,interval:7,reserve:0,aid:0},
  objectives:{key:"objective_"+id,title:"Objective "+id,resource,threshold:100,town:0,comparison:"at_least",metric:"resource",outcome:"milestone"}
 }[kind];
}
function syncAuthor(){authorJSON.value=JSON.stringify(authorDraft,null,2);$("scenario-status").textContent="Edited · validate before creation";}
function authorControl(record,key,type){
 const label=node("label",key.replaceAll("_"," ")), input=node(Array.isArray(type)?"select":"input");
 if(Array.isArray(type)){for(const v of type){const opt=node("option",v);opt.value=v;input.append(opt)}}
 else{input.type=type==="number"?"number":"text";if(type==="number")input.step="1";}
 input.value=type==="ids"?(record[key]||[]).join(", "):record[key]??(Array.isArray(type)?type[0]:type==="number"?0:"");
 input.addEventListener("change",()=>{
  if(type==="number"&&!Number.isSafeInteger(input.valueAsNumber)){input.setCustomValidity("Enter a whole number");input.reportValidity();return;}
  input.setCustomValidity("");
  if(type==="ids"){
   const ids=input.value.split(",").map(v=>v.trim());
   if(ids.some(v=>!/^\d+$/.test(v)||!Number.isSafeInteger(Number(v)))){input.setCustomValidity("Enter comma-separated settlement IDs");input.reportValidity();return;}
   record[key]=ids.map(Number);
  }else record[key]=type==="number"?input.valueAsNumber:input.value;
  syncAuthor();
 });
 label.append(input);return label;
}
function renderAuthor(){
 clear(authorForm);authorForm.hidden=false;
 const basic=node("div",undefined,"form-row");
 for(const [key,type] of Object.entries({name:"text",max_population:"number",drought_chance:"number",raid_chance:"number",days_per_year:"number"}))basic.append(authorControl(authorDraft,key,type));
 authorForm.append(node("h3","World settings"),basic);
 if(!authorDraft.systems){
  authorForm.append(button("Enable custom systems",()=>{authorDraft.systems={resources:[authorDefault("resources",1)],jobs:[],factions:[],objectives:[]};syncAuthor();renderAuthor()}));
 }
 if(authorDraft.systems){
  const flags=node("div",undefined,"form-row");
  for(const [key,title] of [["politics","Dynamic faction politics"],["specialties","Stable authored professions"],["stop_on_outcome","Stop when victory or defeat is reached"]]){
   const label=node("label",title),input=node("input");input.type="checkbox";input.checked=!!authorDraft.systems[key];
   input.addEventListener("change",()=>{authorDraft.systems[key]=input.checked;syncAuthor()});label.prepend(input);flags.append(label);
  }
  authorForm.append(flags);
 }
 for(const [kind,fields] of Object.entries(authorFields)){
  if(kind!=="towns"&&!authorDraft.systems)continue;
  const owner=kind==="towns"?authorDraft:authorDraft.systems;
  const records=owner[kind]??(owner[kind]=[]);
  const section=node("section",undefined,"author-section");section.append(node("h3",kind[0].toUpperCase()+kind.slice(1)));
  for(const [i,record] of records.entries()){
   const group=node("fieldset",undefined,"author-record"), legend=node("legend",kind.slice(0,-1)+" "+(i+1)), grid=node("div",undefined,"form-row");
   group.append(legend,grid);
   for(const [key,type] of Object.entries(fields))grid.append(authorControl(record,key,type));
   group.append(button("Remove",()=>{records.splice(i,1);syncAuthor();renderAuthor()}));section.append(group);
  }
  const add=button("Add "+kind.slice(0,-1),()=>{let id=records.length+1;while(records.some(r=>r.key===authorDefault(kind,id).key&&r.key!==undefined))id++;records.push(authorDefault(kind,id));syncAuthor();renderAuthor()});
  add.disabled=records.length>=authorLimits[kind];section.append(add);authorForm.append(section);
 }
}
$("scenario-form-load").onclick=async()=>{
 try{
  if(!authorJSON.value.trim())authorJSON.value=JSON.stringify(await api("scenario_example"),null,2);
  const result=await api("validate_scenario",{scenario:JSON.parse(authorJSON.value)});
  authorDraft=result.scenario;authorJSON.value=JSON.stringify(authorDraft,null,2);renderAuthor();$("scenario-status").textContent="Visual editor loaded";
 }catch(e){$("scenario-status").textContent=e.message;authorForm.hidden=true}
};
authorJSON.addEventListener("input",()=>{authorDraft=null;authorForm.hidden=true});
$("scenario-example").addEventListener("click",()=>{authorDraft=null;authorForm.hidden=true});
