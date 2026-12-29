"use strict";
const $=id=>document.getElementById(id), token=document.querySelector('meta[name="studio-token"]').content;
let selectedRoute=null;
let state=null,queue=Promise.resolve(),lastJob="",selected=0,displayedRevision=-1,filterTypes="";
const palette=["#91e3a2","#efb07b","#ed777e","#a9b5fc","#f0df82","#70d6dd","#d5a1ee","#c8d0d1","#ff95c0","#9cb2ff","#9ee3dc","#cddc65","#d6a885","#9fa7ad","#7bcd64","#f1b7ff"];
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
async function api(op,fields={}){const res=await fetch("/api",{method:"POST",headers:{"Content-Type":"application/json","X-Studio-Token":token},body:JSON.stringify({op,...fields})});if(!res.ok)throw Error("Request rejected. Check input or refresh the saved revision.");return res.json()}
const pack=()=>JSON.parse($("pack").value),seed=()=>Number($("seed").value);
function notice(text){$("error").textContent=text}
function refreshClockEditor(){
 try{const p=pack();$("living-clock").disabled=p.schema!==1;$("living-agents").disabled=![1,2].includes(p.schema);$("autonomous-minds").disabled=![1,2,3].includes(p.schema);$("navigation").disabled=![1,2,3,4].includes(p.schema)}
 catch{$("living-clock").disabled=true;$("living-agents").disabled=true;$("autonomous-minds").disabled=true;$("navigation").disabled=true}
}
function invalidateContractEvidence(){
 $("architect-details").hidden=true;
 $("architect-status").textContent="Pack timing changed. Previous contract evidence does not apply; verify the updated pack again.";
}
function editPack(){const p=pack(),root=$("editor");root.replaceChildren();
 function update(){ $("pack").value=JSON.stringify(p,null,2); editPack() }
 function actionButton(title,fn){const b=node("button",title);b.type="button";b.onclick=fn;return b}
 const top=node("div",undefined,"fields");for(const k of ["name","width","height","capacity"])field(top,k,p,k);root.append(top);
 function field(parent,title,obj,k){const label=node("label",title),input=node("input");input.value=obj[k];if(typeof obj[k]==="number")input.type="number";input.addEventListener("change",()=>{obj[k]=input.type==="number"?Number(input.value):input.value;$("pack").value=JSON.stringify(p,null,2)});label.append(input);parent.append(label)}
 if(p.schema>=2&&p.clock){
  const section=node("details");section.append(node("summary","Living clock schedules"),node("p","Movement windows may wrap midnight. Unscheduled rules run at midnight on their original day interval. Use rule IDs from Behavior rules."));
  for(const [key,title,defaults] of [["movement","Hourly movement",{rule:p.rules[0]?.id||"",hours:2,start:0,end:23}],["daily","Daily hour override",{rule:p.rules[0]?.id||"",hour:12}]]){
   const detail=node("fieldset");detail.append(node("legend",title));
   p.clock[key].forEach((record,index)=>{const row=node("div",undefined,"fields");for(const k of Object.keys(record))field(row,k,record,k);
    row.append(actionButton("Remove schedule",()=>{p.clock[key].splice(index,1);update()}));detail.append(row)});
   detail.append(actionButton("Add schedule",()=>{p.clock[key].push({...defaults});update()}));section.append(detail);
  }root.append(section);
 }
 if(p.schema>=3&&Array.isArray(p.activities)){
  const section=node("details");section.append(node("summary","Living Agents interactions"),node("p","Each tag must match an actual single-effect rule. Hours 0 keeps the original daily schedule. Review kind, hours and active window."));
  p.activities.forEach((record,index)=>{const row=node("div",undefined,"fields");for(const k of Object.keys(record))field(row,k,record,k);row.append(actionButton("Remove interaction",()=>{p.activities.splice(index,1);update()}));section.append(row)});
  section.append(actionButton("Add interaction",()=>{p.activities.push({rule:"",kind:"conversation",hours:0,start:0,end:23});update()}));root.append(section);
 }
 if(p.schema>=4&&p.minds){
  const detail=node("details");detail.append(node("summary","Autonomous Minds types"),node("p","Choose controlled type identifiers. Only eligible actor movement competes; other rules remain authored."));
  for(const t of p.types){const label=node("label",t.label,"mind-type-option"),input=node("input");input.type="checkbox";input.checked=p.minds.types.includes(t.id);
   input.addEventListener("change",()=>{p.minds.types=input.checked?[...p.minds.types,t.id]:p.minds.types.filter(id=>id!==t.id);$("pack").value=JSON.stringify(p,null,2)});label.prepend(input);detail.append(label);}
  root.append(detail);
 }
 if(p.schema===5&&p.terrain){
  const detail=node("details");detail.append(node("summary","Navigation terrain"),node("p","Edit blocked and road coordinates [x,y]. Obstacles cannot overlap roads or any initial spawn area."));
  for(const k of ["blocked","roads"]){const label=node("label",k==="blocked"?"Impassable cells (JSON)":"Road cells (JSON)"),input=node("textarea");input.rows=4;input.value=JSON.stringify(p.terrain[k]);input.addEventListener("change",()=>{try{const cells=JSON.parse(input.value);if(!Array.isArray(cells))throw Error("Expected a coordinate array");p.terrain[k]=cells;$("pack").value=JSON.stringify(p,null,2);notice("")}catch(e){notice(e.message);input.value=JSON.stringify(p.terrain[k])}});label.append(input);detail.append(label)}
  root.append(detail);
 }
 for(const [name,items] of [["Entity types",p.types],["Initial groups",p.groups],["Behavior rules",p.rules]]){
  const section=node("details");section.append(node("summary",name));
  items.forEach((item,index)=>{const row=node("fieldset");row.append(node("legend",item.label||item.type||item.id));
    const fields=node("div",undefined,"fields");for(const k of Object.keys(item))if(!Array.isArray(item[k]))field(fields,k,item,k);row.append(fields);
    for(const k of ["attributes","conditions","effects"]){if(!Array.isArray(item[k]))continue;const detail=node("details");detail.append(node("summary",k));
      item[k].forEach((record,recordIndex)=>{const group=node("div",undefined,"fields");for(const key of Object.keys(record))field(group,key,record,key);group.append(actionButton("Remove "+k.slice(0,-1),()=>{item[k].splice(recordIndex,1);update()}));detail.append(group)});
      const defaults={attributes:{id:"new_stat",min:0,max:100,default:0},conditions:{side:"actor",attr:"new_stat",cmp:"ge",value:0},effects:{op:"emit",side:"actor",attr:"",value:0,type:""}};detail.append(actionButton("Add "+k.slice(0,-1),()=>{item[k].push({...defaults[k]});update()}));row.append(detail)}
    row.append(actionButton("Remove record",()=>{items.splice(index,1);update()}));section.append(row)});
    const first=p.types[0]?.id||"new_type";const defaults={"Entity types":{id:"new_type",label:"New type",attributes:[]},"Initial groups":{type:first,count:1,x:0,y:0,spread:0},"Behavior rules":{id:"new_rule",label:"New rule",actor:first,target:"",radius:0,interval:1,chance:1000,priority:0,conditions:[],effects:[{op:"emit",side:"actor",attr:"",value:0,type:""}]}};
    section.append(actionButton("Add record",()=>{items.push(defaults[name]);update()}));root.append(section)}
}
function renderLab(r){
 const s=r.summary,list=values=>values.length?values.join(", "):"None";
 $("lab-overview").textContent=r.seed_count+" seeds × "+r.days+" days · Exact replay passed · Final entities "+s.minimum_final_population+"–"+s.maximum_final_population;
 $("lab-findings").replaceChildren(...[
  "Inactive rules: "+list(s.inactive_rules),
  "Intermittent rules: "+list(s.intermittent_rules),
  "Events without state changes: "+list(s.events_without_changes_rules),
  "Seeds without state changes: "+list(s.no_state_change_seeds),
  "Seeds at half initial population or less: "+list(s.half_population_seeds),
  "Extinction seeds: "+list(s.extinction_seeds),
  "Capacity reached: "+list(s.capacity_seeds),
  ...(s.crowding_alerts||[]).map(x=>x.type+" — sustained crowding in seeds "+list(x.seeds)+"; peak "+x.peak_same_cell+" on a tile (review intended gatherings)"),
  ...s.type_population_alerts.map(x=>x.type+" — half initial population or less: "+list(x.half_population_seeds)+"; absent: "+list(x.zero_population_seeds)),
  ...r.stock_pressure.map(x=>x.attribute+" — all at floor: "+x.all_at_floor_seeds+", all at ceiling: "+x.all_at_ceiling_seeds+", split bounds: "+x.split_bounds_seeds+", no holders: "+x.no_holders_seeds+" (seed counts); net change range "+x.min_net_change+" to "+x.max_net_change)
 ].map(t=>node("li",t)));
 $("lab-report").textContent=JSON.stringify(r,null,2);
 $("lab-summary").hidden=false;
}
function renderArchitect(op,r){
 if(op==="requirements"){$("contract").value=JSON.stringify(r,null,2);$("architect-status").textContent="Review every assertion and unsupported request before compiling.";return}
 $("architect-status").textContent=r.accepted?"Sampled contract passed on three seeds. Review evidence and unsupported requests before creating.":"No draft passed the contract. No new pack accepted.";
 $("architect-details").hidden=false;$("architect-report").textContent=JSON.stringify({...r,pack:r.pack?"Accepted pack available below":undefined},null,2);
 if(r.accepted){$("pack").value=JSON.stringify(r.pack,null,2);$("editor").replaceChildren()}
}
// Original, procedural 2.5D art. All scenery is a presentation layer only.
let mapFocus=null;
// Animation is browser-only. Never fabricate a movement rule, persist a
// fractional coordinate, or replay an unseen sequence of engine actions.
const MOTION_MS=760, FRAME_MS=1000/30;
let mapMotion=new Map(),mapCues=[],mapFrame=0,lastMapFrame=-Infinity;
function motionSample(e,motions,now){
 const m=motions.get(e.id);
 if(!m)return {x:e.x,y:e.y,progress:1,moving:false,facing:1,distance:0};
 const progress=Math.max(0,Math.min(1,(now-m.start)/MOTION_MS));
 // Smoothstep stops cleanly before the next observed simulation day.
 const t=progress*progress*(3-2*progress);
 if(m.points?.length>1){
  const offset=t*(m.points.length-1),i=Math.min(m.points.length-2,Math.floor(offset)),part=offset-i;
  const a=m.points[i],b=m.points[i+1],dx=b[0]-a[0],dy=b[1]-a[1];
  return {x:progress===1?e.x:a[0]+dx*part,y:progress===1?e.y:a[1]+dy*part,progress,moving:progress<1,facing:dx>dy?1:-1,distance:m.distance};
 }
 return {x:progress===1?e.x:m.x+(e.x-m.x)*t,y:progress===1?e.y:m.y+(e.y-m.y)*t,
  progress,moving:progress<1,facing:m.facing,distance:m.distance};
}
const clockStamp=w=>w.summary.day*24+(w.summary.hour??0);
function nextMotion(previous,current,motions,now,enabled=true){
 const result=new Map();
 if(!enabled||!previous||clockStamp(current)<=clockStamp(previous)||String(current.map_seed)!==String(previous.map_seed))return result;
 const old=new Map(previous.entities.map(e=>[e.id,e]));
 const routed=!!current.spec?.terrain,tracks=new Map(),blocked=new Set((current.spec?.terrain?.blocked||[]).map(p=>p.join(",")));
 if(routed)for(const step of current.movement_steps||[]){
  if(step.event<=previous.summary.events||step.event>current.summary.events)continue;
  if(!tracks.has(step.entity))tracks.set(step.entity,[]);
  tracks.get(step.entity).push(step);
 }
 for(const e of current.entities){
  const prior=old.get(e.id);if(!prior)continue; // New entities appear at their actual spawn cell.
  const sampled=motionSample(prior,motions,now),existing=motions.get(e.id);
  if(prior.x===e.x&&prior.y===e.y){if(existing)result.set(e.id,existing);continue}
  if(routed){
   // Do not draw a shortcut through an obstacle when a batch skipped snapshots.
   // Animate only contiguous recorded cardinal steps. If evidence is missing
   // (or one mixed event contains several steps), show the authoritative cell.
   let points=[[prior.x,prior.y]],valid=true;
   for(const step of tracks.get(e.id)||[]){
    const last=points[points.length-1],a=step.from,b=step.to;
    if(a[0]!==last[0]||a[1]!==last[1]||Math.abs(b[0]-a[0])+Math.abs(b[1]-a[1])!==1||blocked.has(b.join(","))){valid=false;break}
    points.push(b);
   }
   const last=points[points.length-1];
   if(valid&&points.length>1&&last[0]===e.x&&last[1]===e.y){
    if(existing?.points&&sampled.moving){
     const t=Math.max(0,Math.min(1,(now-existing.start)/MOTION_MS)),i=Math.min(existing.points.length-2,Math.floor(t*t*(3-2*t)*(existing.points.length-1)));
     const prefix=[[sampled.x,sampled.y],...existing.points.slice(i+1,-1)];
     if(prefix.length+points.length<=64)points=[...prefix,...points];
    }
    result.set(e.id,{points,start:now,x:points[0][0],y:points[0][1],distance:points.length-1,facing:sampled.facing});
   }
   continue;
  }
  const dx=e.x-sampled.x,dy=e.y-sampled.y,distance=Math.hypot(dx,dy);
  if(distance<1e-6)continue;
  result.set(e.id,{x:sampled.x,y:sampled.y,start:now,distance,facing:Math.abs(dx-dy)>.001?(dx>dy?1:-1):sampled.facing});
 }
 return result;
}

// Cues are a bounded playback of newly observed, recorded interactions, not an
// additional simulation. A reload or skipped clock cannot replay old effects.
function nextActivityCues(previous,current,existing,now,enabled=true){
 if(!enabled||!previous||!Array.isArray(current.activities)||String(current.map_seed)!==String(previous.map_seed)||clockStamp(current)<clockStamp(previous))return [];
 const active=existing.filter(c=>now<c.start+c.duration);
 if(clockStamp(current)===clockStamp(previous))return active;
 const fresh=current.activities.filter(a=>a.id>previous.summary.events&&a.id<=current.summary.events);
 // Reserve one cue per kind before filling the bounded queue with newer events.
 const latest=fresh.slice().reverse(),chosen=[],kinds=new Set();
 for(const a of latest)if(!kinds.has(a.kind)){kinds.add(a.kind);chosen.push(a)}
 for(const a of latest)if(chosen.length<8&&!chosen.includes(a))chosen.push(a);
 const added=chosen.map(a=>({activity:a,start:now,duration:a.kind==="conversation"?2100:950}));
 return [...added,...active].slice(0,12);
}
// Presentation only: the active event supplies pose, direction and participant
// IDs. An entity that has left the recorded cell never acts out a stale event.
function activityPoses(cues,now,project,entities=null){
 const poses=new Map(),priority={hit:6,attack:5,changed:5,help:4,receive:3,give:3,rest:3,work:3,speak:2,listen:1};
 function set(person,other,action,strength){
  if(!person)return;
  if(entities){const current=entities.get(person.id);
   if(!current||current.x!==person.x||current.y!==person.y||action!=="changed"&&current.type!==person.type)return;
  }
  const prior=poses.get(person.id);
  // Reciprocal combat can contain both a verified attack and hit in one
  // snapshot. Keep one attack gesture with a brief overlay reaction.
  if(prior?.action==="attack"&&action==="hit"){prior.reactionStrength=Math.max(prior.reactionStrength||0,strength);return}
  const reactionStrength=prior?.action==="hit"&&action==="attack"?prior.strength:0;
  if(prior&&priority[prior.action]>=priority[action]&&!reactionStrength)return;
  const [x]=project(person.x+.5,person.y+.5),[to]=other?project(other.x+.5,other.y+.5):[x];
  poses.set(person.id,{cellX:person.x,cellY:person.y,cellType:person.type,action,strength,reactionStrength,facing:to===x?null:to>x?1:-1});
 }
 for(const c of cues){
  if(now<c.start||now>=c.start+c.duration)continue;
  const a=c.activity,t=(now-c.start)/c.duration,k=Math.sin(Math.PI*t);
  if(a.kind==="combat"){
   set(a.actor,a.target,"attack",k);
   if(t>.13)set(a.target,a.actor,"hit",Math.sin(Math.PI*(t-.13)/.87));
  }else if(a.kind==="conversation"){
   const second=t>=.48;
   set(second?a.target:a.actor,second?a.actor:a.target,"speak",k);
   set(second?a.actor:a.target,second?a.target:a.actor,"listen",k);
  }else if(a.kind==="exchange"){
   set(a.source,a.destination,"give",k);set(a.destination,a.source,"receive",k);
  }else if(a.kind==="aid"){
   set(a.actor,a.target,"help",k);set(a.target,a.actor,"receive",k);
  }else if(a.kind==="recovery"){
   set(a.actor,a.target,"rest",k);set(a.target,a.actor,"help",k);
  }else if(a.kind==="conversion")set(a.destination,a.source,"changed",k);
  else if(a.kind==="production")set(a.actor,null,"work",k);
 }
 return poses;
}
function currentActivity(e,poses){
 const action=poses.get(e.id);
 return action&&action.cellX===e.x&&action.cellY===e.y&&(action.cellType===e.type||action.action==="changed")?action:null;
}
// Resolve a bounded, shared arrangement for visible entities on one cell.
// The display coordinates are never written back to the entity or engine.
function cellSlots(items,poses,actions,appearances,selectedId){
 const groups=new Map();
 for(const e of items){if(!groups.has(e.type))groups.set(e.type,[]);groups.get(e.type).push(e)}
 const visible=[];
 for(const group of groups.values()){
  group.sort((a,b)=>a.id-b.id);
  const rep=group.find(e=>e.id===selectedId)||group[0];
  visible.push(...(group.length>3?group.filter(e=>e===rep||poses.get(e.id)?.moving||currentActivity(e,actions)):group));
 }
 const isStatic=e=>!characterRoles.has(appearances.get(e.type))&&appearances.get(e.type)!=="animal"&&!poses.get(e.id)?.moving;
 visible.sort((a,b)=>Number(isStatic(b))-Number(isStatic(a))||a.id-b.id);
 // Place a stationary prop in the centre and its visitors around it.
 // With only two mobile characters, opposite slots are more readable.
 const ring=[[-.32,.32],[.32,-.32],[-.32,-.32],[.32,.32],[-.43,0],[.43,0],[0,-.43],[0,.43]];
 const slots=visible.length===1?[[0,0]]:visible.length===2&&!isStatic(visible[0])?ring:[[0,0],...ring];
 // Dense animated crowds get a bounded set of smaller additional slots;
 // at extreme density only population badges can represent every member.
 for(const x of [-.42,-.21,0,.21,.42])for(const y of [-.42,-.21,0,.21,.42])
  if(!slots.some(([a,b])=>Math.abs(a-x)<.06&&Math.abs(b-y)<.06))slots.push([x,y]);
 return visible.map((e,i)=>({entity:e,dx:slots[i%slots.length][0],dy:slots[i%slots.length][1]}));
}
function drawActivityCues(ctx,project,s,W,H,cues,now,anchors=new Map()){
 const visible=cues.filter(c=>now>=c.start&&now<c.start+c.duration);
 const locate=e=>{const anchor=anchors.get(e.id);const [x,y]=anchor&&anchor.cellX===e.x&&anchor.cellY===e.y?[anchor.x,anchor.y]:project(e.x+.5,e.y+.5);return [x,y-Math.max(5,s*.70)]};
 const colors={combat:"#ffc15e",conversation:"#d7ecff",exchange:"#f0d17f",aid:"#8ff0bd",recovery:"#8ff0bd",conversion:"#d8bcff",production:"#f0d17f"};
 const boxes=[],labels=[],combatTotals=new Map();
 function bubble(x,y,message,color){
  if(x<-20||x>W+20||y<-20||y>H+20||boxes.length>=6)return;
  ctx.font="bold 12px sans-serif";const text=message.length>38?message.slice(0,35)+"…":message;
  const width=ctx.measureText(text).width+14,height=20;
  // Try nearby non-overlapping slots. If no readable slot exists, the full
  // detail remains in Recent interactions rather than drawing unreadable text.
  const options=[[0,-25],[0,-50],[-width/2-6,-25],[width/2+6,-25],[0,10],[0,-75]];
  let box;
  for(const [dx,dy] of options){
   const bx=Math.max(3,Math.min(W-width-3,x-width/2+dx)),by=Math.max(4,Math.min(H-24,y+dy));
   if(!boxes.some(b=>bx<b.x+b.w+3&&bx+width+3>b.x&&by<b.y+b.h+3&&by+height+3>b.y)){
    box={x:bx,y:by,w:width,h:height};break;
   }
  }
  if(!box)return;boxes.push(box);
  labels.push({box,x,y,text,color,alpha:ctx.globalAlpha});
 }
 ctx.save();
 let conversations=0;
 for(const cue of visible){
  const a=cue.activity,t=(now-cue.start)/cue.duration,color=colors[a.kind];
  if(!color||!a.source)continue;
  const [x,y]=locate(a.source),[tx,ty]=locate(a.destination||a.source);
  ctx.globalAlpha=Math.min(1,(1-t)*3);
  if(a.kind==="conversation"){
   if(++conversations>2)continue;
   const second=t>=.48,line=a.dialogue[second?1:0],person=second?a.target:a.actor;
   if(line&&person){const [sx,sy]=locate(person);bubble(sx,sy,line.text,color)}
   continue;
  }
  if(a.kind==="combat"||a.kind==="exchange"){
   const u=Math.min(1,t*2.2),px=x+(tx-x)*u,py=y+(ty-y)*u;
   if(a.kind==="combat"&&t<.62){
    const back=Math.max(0,u-.22);
    strokeLine(ctx,[[x+(tx-x)*back,y+(ty-y)*back],[px,py]],color,Math.max(2,s*.09));
    ellipse(ctx,x,y,Math.max(2,s*.16)*(1-t),Math.max(2,s*.13)*(1-t),"#fff0bc");
   }
   if(a.kind==="exchange"&&t<.65)ellipse(ctx,px,py,Math.max(3,s*.13),Math.max(3,s*.13),color);
  }
  const radius=Math.max(6,s*.30)*(1+t);
  ctx.beginPath();ctx.arc(tx,ty,radius,0,Math.PI*2);ctx.lineWidth=2;ctx.strokeStyle=color;ctx.stroke();
  if(t>.15){
   if(a.kind==="combat"){
    const key=a.destination.id+":"+a.day+":"+a.hour,prior=combatTotals.get(key);
    if(prior){prior.amount+=a.amount;prior.count++}
    else combatTotals.set(key,{amount:a.amount,count:1,x:tx,y:ty-t*12,color,alpha:ctx.globalAlpha});
   }else{const label=a.kind==="conversion"?"Changed":a.kind==="exchange"?"↔ "+a.amount+" "+a.attribute:"+"+a.amount+" "+a.attribute;bubble(tx,ty-t*12,label,color)}
  }
 }
 for(const hit of combatTotals.values()){ctx.globalAlpha=hit.alpha;bubble(hit.x,hit.y,"−"+hit.amount+" health"+(hit.count>1?" ("+hit.count+" hits)":""),hit.color)}
 // All trails, pulses and leader lines are below all label backgrounds.
 // This avoids a later effect drawing through an earlier damage label.
 for(const {box,x,y,color,alpha} of labels){
  const {x:bx,y:by,w,h}=box,tailX=Math.max(bx+4,Math.min(bx+w-4,x)),tailY=y>=by+h?by+h:by;
  ctx.globalAlpha=alpha;strokeLine(ctx,[[tailX,tailY],[x,y]],color,1);
 }
 for(const {box,text,color,alpha} of labels){
  const {x:bx,y:by,w,h}=box;ctx.globalAlpha=alpha;
  ctx.fillStyle="#102622";ctx.fillRect(bx,by,w,h);
  ctx.strokeStyle=color;ctx.lineWidth=1;ctx.strokeRect(bx,by,w,h);
  ctx.font="bold 12px sans-serif";ctx.fillStyle=color;ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillText(text,bx+w/2,by+10);
 }
 ctx.restore();
}

function gaitPose(role,pose){
 const facing=pose?.facing??1;
 if(!pose?.moving)return {facing,stride:0,liftA:0,liftB:0,bob:0,arm:0};
 const undead=role==="zombie"||role==="horde",infected=role==="infected",robot=role==="robot",animal=role==="animal";
 const cadence=undead?.7:infected?.85:animal?1.7:robot?1:1.35;
 const phase=pose.progress*Math.PI*2*Math.min(7,Math.max(1,pose.distance*cadence));
 const envelope=Math.min(1,pose.progress*8,(1-pose.progress)*8),wave=Math.sin(phase)*envelope;
 return {facing,stride:wave*(undead?.14:infected?.17:animal?.23:.22),
  liftA:Math.max(0,wave)*(undead?.07:.13),liftB:Math.max(0,-wave)*(undead?.045:.13),
  bob:-Math.abs(wave)*(robot?.025:undead?.035:.075),arm:wave*(undead?.04:.16)};
}

function visualHash(x,y,salt=0){return Math.imul(x+73,73856093)^Math.imul(y+97,19349663)^Math.imul(salt+19,83492791)}
function poly(ctx,points,fill,stroke){ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fillStyle=fill;ctx.fill();if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=.7;ctx.stroke()}}
function ellipse(ctx,x,y,rx,ry,color){ctx.beginPath();ctx.ellipse(x,y,Math.max(.1,rx),Math.max(.1,ry),0,0,Math.PI*2);ctx.fillStyle=color;ctx.fill()}
// Presentation-only roles. Prefer a meaningful type identifier, then its
// human-readable label. Unknown mobile entities get a neutral silhouette;
// unknown static entities retain a neutral marker. Nothing here changes rules.
const appearanceStyles={auto:"Automatic",civilian:"Civilian",survivor:"Survivor",infected:"Infected civilian",zombie:"Zombie",horde:"Horde leader",farmer:"Farmer",merchant:"Merchant",guard:"Guard / soldier",medic:"Medic",worker:"Worker / courier",robot:"Robot / android",mage:"Mage / fantasy adventurer",animal:"Animal / creature",mobile:"Unknown mobile entity",market:"Market stall",building:"Building / shelter",field:"Field / crops",cache:"Supply crate",request:"Request / objective",crystal:"Crystal / energy",vehicle:"Vehicle",unknown:"Unknown object"};
const visualOverrides=new Map();
function classifyRole(text){
 const words=new Set(String(text).toLowerCase().match(/[a-z0-9]+/g)||[]);
 // Simple plural aliases, without substring matches (e.g. cargo != car).
 for(const word of [...words]){if(word.length>3&&word.endsWith("s"))words.add(word.slice(0,-1));if(word.endsWith("ies"))words.add(word.slice(0,-3)+"y")}
 const has=(...tokens)=>tokens.some(t=>words.has(t));
 if(has("request","quest","objective","mission","alert","signal"))return "request";
 if(has("supply","cache","crate","stockpile","chest","cargo","parcel","barrel")&&!has("courier","worker","merchant","trader","runner","robot","drone","truck","vehicle","wagon"))return "cache";
 // A zombie hunter is a hunter; an undead guard or infected medic
 // still represents its transformed state, not its former occupation.
 const personJob=has("guard","soldier","knight","hunter","militia","officer","ranger","police","medic","doctor","nurse","healer","paramedic","farmer","rancher","gardener","grower","harvester","merchant","trader","vendor","shopkeeper","courier","worker","builder","engineer","miner","weaver","artisan","blacksmith","mechanic","runner","laborer","mage","wizard","witch","sorcerer","adventurer","cleric","warlock");
 const location=has("shelter","house","depot","workshop","building","hospital","warehouse","station","castle","tower","home","bunker","hut","field","crop","garden","farm","orchard","plantation","market","stall","shop","bazaar","crystal","gem","lantern","energy","ore","mineral","relic","artifact","vehicle","car","truck","wagon","caravan","cart","ship","rover","spaceship","train");
 if(!location||personJob){
  if(has("horde")||has("undead","zombie")&&has("leader","boss","alpha"))return "horde";
  if(has("zombie","undead","walker","ghoul")&&!has("hunter","slayer"))return "zombie";
  if(has("infected","exposed","sick","carrier")&&!has("hunter","slayer"))return "infected";
 }
 if(has("guard","soldier","knight","hunter","slayer","militia","officer","ranger","police"))return "guard";
 if(has("medic","doctor","nurse","healer","paramedic"))return "medic";
 if(has("robot","android","drone","automaton","droid","mech","bot"))return "robot";
 if(has("farmer","rancher","gardener","grower","harvester"))return "farmer";
 if(has("merchant","trader","vendor","shopkeeper","seller"))return "merchant";
 if(has("courier","worker","builder","engineer","miner","weaver","artisan","blacksmith","mechanic","runner","laborer"))return "worker";
 if(has("mage","wizard","witch","sorcerer","adventurer","cleric","warlock"))return "mage";
 if(has("market","stall","shop","bazaar"))return "market";
 if(has("shelter","house","depot","workshop","building","hospital","warehouse","station","castle","tower","home","bunker","hut"))return "building";
 if(has("field","crop","garden","farm","orchard","plantation"))return "field";
 if(has("crystal","gem","lantern","energy","ore","mineral","relic","artifact"))return "crystal";
 if(has("vehicle","car","truck","wagon","caravan","cart","ship","rover","spaceship","train"))return "vehicle";
 if(has("animal","beast","wolf","dog","cat","deer","horse","cow","cattle","sheep","goat","monster","creature","dragon","boar"))return "animal";
 if(has("survivor","refugee","scavenger","explorer","settler"))return "survivor";
 if(has("civilian","citizen","villager","resident","human","person","people","npc","student","child","adult","patient","traveler","traveller"))return "civilian";
 return null;
}
function appearanceFor(t,mobile,overrides=visualOverrides){
 const chosen=overrides.get(t.id);
 if(chosen&&chosen!=="auto"&&Object.hasOwn(appearanceStyles,chosen))return chosen;
 return classifyRole(t.id)||classifyRole(t.label)||(mobile?"mobile":"unknown");
}
function movementTypes(spec){
 return new Set(spec.rules.flatMap(r=>r.effects.filter(e=>["approach","wander","disperse"].includes(e.op)).map(e=>r[e.side])));
}
function strokeLine(ctx,points,color,width){
 ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=Math.max(.7,width);ctx.lineCap="round";ctx.lineJoin="round";
 points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();
}
function guardUniform(color){
 // The authored entity type's existing legend colour is the accent. Distinct
 // abstract markings remain readable without relying solely on hue.
 const i=Math.max(0,palette.indexOf(color));
 const mix=(other,t)=>"#"+[1,3,5].map(n=>Math.round(parseInt(color.slice(n,n+2),16)*t+parseInt(other.slice(n,n+2),16)*(1-t)).toString(16).padStart(2,"0")).join("");
 return {shirt:mix("#34434e",.48),cap:mix("#43535e",.65),accent:color,marks:1+i%3,shape:i%2};
}
function drawCharacter(ctx,sx,sy,s,e,role,color,pose=null){
 // Oversized readable silhouettes anchored at the real entity cell.
 const shade=(visualHash(e.id,2)>>>0)%3,skin=["#e6bd92","#bd865d","#8e6048"][shade],hair=["#493628","#734a37","#302c30"][shade];
 let face=skin,shirt=color,pants="#46514c",boots="#473b32";
 const zombie=role==="zombie"||role==="horde",infected=role==="infected",horde=role==="horde";
 if(zombie){face=horde?"#80936e":"#9cb48b";shirt=horde?"#433d54":["#65785e","#6e6c55","#75816c"][shade];pants="#4b5551";boots="#343a35"}
 if(infected){face="#c2bc91";shirt="#bd9259";pants="#615d50"}
 if(role==="survivor"){shirt=["#43776d","#667b49","#5b7382"][shade];pants="#605744"}
 const uniform=role==="guard"?guardUniform(color):null;
 if(uniform){shirt=uniform.shirt;pants="#394751"}
 if(role==="medic"){shirt="#e7e6d8";pants="#53717b"}
 if(role==="farmer"){shirt="#d3a55d";pants="#627346"}
 if(role==="merchant"){shirt=["#ac6a52","#9471ad","#417d88"][shade];pants="#5f463b"}
 if(role==="worker"){shirt="#577c8b";pants="#535c59"}
 if(role==="mage"){shirt=["#785aa0","#437d91","#ad7850"][shade];pants="#473f59"}
 if(role==="mobile"){face="#c3cad1";shirt=color;pants="#3b4b55"}
 const g=gaitPose(role,pose),action=pose?.action,k=Math.max(0,pose?.strength??0),reaction=Math.max(0,pose?.reactionStrength??0);
 if(action){g.facing=pose.actionFacing??g.facing;
  if(action==="hit"||action==="changed"){g.bob+=.11*k;g.stride*=.3;sx-=g.facing*s*.10*k}
  if(reaction)g.bob+=.06*reaction;
  if(action==="rest")g.bob+=.10*k;
 }
 const h=horde?1.20:1, x=(v)=>sx+v*s*h*g.facing,y=(v)=>sy+(v+(v<-.28?g.bob:0))*s*h;
 const line=(pts,c,w)=>strokeLine(ctx,pts.map(([a,b])=>[x(a),y(b)]),c,w*s*h);
 const oval=(a,b,rx,ry,c)=>ellipse(ctx,x(a),y(b),rx*s*h,ry*s*h,c);
 const shape=(pts,c,edge)=>poly(ctx,pts.map(([a,b])=>[x(a),y(b)]),c,edge);
 if(role==="robot"){
  line([[-.24,-.42],[-.22+g.stride,-.05-g.liftA]],"#34474d",.19);line([[.24,-.42],[.22-g.stride,-.05-g.liftB]],"#34474d",.19);
  oval(-.22+g.stride,-.025-g.liftA,.17,.07,"#23383d");oval(.22-g.stride,-.025-g.liftB,.17,.07,"#23383d");
  shape([[-.36,-.93],[.36,-.93],[.30,-.35],[-.30,-.35]],"#758994","#263b43");
  shape([[-.25,-.82],[.25,-.82],[.25,-.5],[-.25,-.5]],"#374d58");oval(0,-.65,.08,.095,color);
  line([[-.37,-.85],[-.49-g.arm,-.48]],"#819ca3",.12);line([[.37,-.85],[.49+g.arm,-.48]],"#819ca3",.12);
  shape([[-.31,-1.42],[.31,-1.42],[.35,-1.04],[-.35,-1.04]],"#a5b8bf","#2e4650");
  shape([[-.23,-1.31],[.23,-1.31],[.23,-1.14],[-.23,-1.14]],"#243b45");
  oval(-.11,-1.22,.065,.045,"#7ff4fc");oval(.11,-1.22,.065,.045,"#7ff4fc");
  line([[.05,-1.42],[.12,-1.61]],"#607980",.055);oval(.12,-1.61,.055,.055,"#7ff4fc");
  if(action==="attack"||action==="give"||action==="help"||action==="work")line([[.3,-.82],[.72,-.72-.10*k]],"#819ca3",.16);return
 }
 // Legs and boots: undead limp rather than standing like healthy civilians.
 line([[-.15,-.33],[-.21+g.stride,-.035-g.liftA]],pants,.18);
 line([[.16,-.33],[(zombie?.29:.18)-g.stride,-.045-g.liftB]],pants,.18);
 oval(-.20+g.stride,-.018-g.liftA,.14,.07,boots);oval((zombie?.30:.19)-g.stride,-.018-g.liftB,.14,.07,boots);
 if(role==="survivor"){shape([[-.39,-.91],[-.05,-1.02],[.05,-.43],[-.39,-.42]],"#806d49","#3e473c");line([[-.26,-.81],[-.27,-.47]],"#b2a075",.06)}
 // Arms: visibly extended for zombies, neutral or carrying for people.
 if(zombie){line([[-.30,-.88],[-.48,-.74],[-.61,-.72-g.arm]],face,.14);line([[.30,-.86],[.50,-.76],[.68,-.79+g.arm]],face,.14);oval(-.63,-.71-g.arm,.075,.065,face);oval(.69,-.79+g.arm,.075,.065,face)}
 else{line([[-.28,-.9],[-.37-g.arm*.5,-.61],[-.28-g.arm,-.48]],face,.125);line([[.29,-.9],[.38+g.arm*.5,-.65],[.33+g.arm,-.48]],face,.125)}
 const hem=zombie?[[.32,-.34],[.14,-.43],[.02,-.31],[-.16,-.42],[-.34,-.34]]:[[.30,-.34],[-.30,-.34]];
 shape([[-.29,-.96],[.28,-.96],...hem],shirt,"#32443b");
 shape([[.13,-.94],[.28,-.96],[.30,-.34],[.16,-.38]],"#1a2b2b35");
 if(zombie){line([[-.1,-.86],[.02,-.7],[-.08,-.57]],"#394941",.04);if(horde)shape([[-.36,-.90],[-.12,-1.01],[.12,-.84],[.38,-.99],[.42,-.76],[-.4,-.71]],"#4a465c","#292e39")}
 else{shape([[-.28,-.51],[.30,-.51],[.30,-.43],[-.29,-.43]],role==="medic"?"#a8b8b8":"#544b3e");oval(.015,-.47,.055,.05,"#d7c29c")}
 // Face, hair and readable class-specific accessories.
 oval(0,-1.18,.25,.28,face);
 if(zombie){oval(-.1,-1.24,.05,.045,"#293d35");oval(.1,-1.24,.05,.045,"#293d35");oval(-.1,-1.24,.021,.021,"#c8e5bc");oval(.1,-1.24,.021,.021,"#c8e5bc");line([[-.09,-1.10],[.08,-1.085]],"#4d5947",.038);shape([[-.25,-1.26],[-.19,-1.43],[-.06,-1.38],[.09,-1.46],[.23,-1.31],[.19,-1.26]],"#465844");if(horde){shape([[-.27,-1.38],[-.31,-1.60],[-.11,-1.49],[0,-1.66],[.13,-1.48],[.29,-1.59],[.26,-1.35]],"#a39669","#504d3c")}}
 else{
  oval(0,-1.34,.25,.105,hair);oval(-.075,-1.19,.025,.034,"#42362e");oval(.075,-1.19,.025,.034,"#42362e");
  if(shade===2&&role!=="guard"){oval(-.20,-1.22,.085,.15,hair);oval(.20,-1.22,.085,.15,hair)}
  if(infected){line([[-.15,-1.34],[.13,-1.24]],"#ece1c4",.065);oval(.15,-1.12,.04,.047,"#8d9b67");shape([[-.13,-.79],[.13,-.79],[.13,-.62],[-.13,-.62]],"#eac889","#61543c");line([[0,-.76],[0,-.66]],"#6f4935",.035)}
  if(role==="farmer"){oval(0,-1.34,.39,.085,"#c8ab62");oval(0,-1.44,.22,.12,"#e6ca80");line([[.43,-.06],[.49,-.91]],"#8a704a",.05);line([[.40,-.91],[.60,-.91]],"#adb4a7",.06)}
  if(uniform){
   oval(0,-1.37,.31,.13,uniform.cap);
   shape([[-.28,-1.38],[.28,-1.38],[.23,-1.25],[-.23,-1.25]],uniform.shirt);
   line([[-.23,-1.34],[.23,-1.34]],uniform.accent,.06);
   for(let i=0;i<uniform.marks;i++)line([[-.20+i*.13,-.83],[-.20+i*.13,-.70]],uniform.accent,.06);
   if(uniform.shape)shape([[.12,-.66],[.21,-.75],[.30,-.66],[.21,-.57]],uniform.accent);
   else oval(.21,-.66,.075,.075,uniform.accent);
   if(action!=="attack"&&action!=="give"&&action!=="help"){shape([[.25,-.87],[.53,-.84],[.51,-.48],[.38,-.38],[.23,-.5]],"#8b9ba7","#41545d");line([[.37,-.77],[.37,-.50]],uniform.accent,.045)}
  }
  if(role==="medic"){shape([[.19,-.60],[.52,-.60],[.52,-.31],[.19,-.31]],"#e9e3ce","#5e696a");line([[.34,-.55],[.34,-.36]],"#ae665d",.05);line([[.25,-.455],[.43,-.455]],"#ae665d",.05)}
  if(role==="merchant"){shape([[-.21,-.75],[.21,-.75],[.25,-.34],[-.25,-.34]],"#d5c1a1");shape([[.2,-.57],[.51,-.57],[.51,-.33],[.2,-.33]],"#a17948","#685335");oval(.35,-.59,.12,.06,"#b6c878")}
  if(role==="worker"){oval(0,-1.36,.31,.08,"#d1a04d");oval(0,-1.44,.21,.11,"#e7bd65");shape([[.20,-.65],[.50,-.65],[.50,-.33],[.20,-.33]],"#98744b","#594932")}
  if(role==="mage"){shape([[-.39,-1.31],[.39,-1.31],[.16,-1.48],[.04,-1.77],[-.22,-1.48]],shirt,"#47384f");line([[.48,-.04],[.48,-1.24]],"#987149",.06);oval(.48,-1.27,.095,.11,"#9fd4d5")}
  if(role==="survivor"){line([[-.21,-.96],[.17,-.44]],"#c5b28b",.07);oval(.25,-.55,.08,.10,"#d2bc80")}
  if(role==="mobile"){shape([[-.12,-.83],[.12,-.83],[0,-.60]],"#d9e1df")}
 }
 // Abstract fictional action poses. The held effect is emblematic, not a
 // detailed real-world weapon model. All gestures require a recorded event.
 if(action==="attack"){
  const reach=.47+.25*k,level=-.72-.15*k;
  line([[.28,-.89],[.43,-.78],[reach,level]],face,.14);
  if(role==="guard"||role==="survivor"){
   shape([[reach-.06,level-.09],[reach+.21,level-.09],[reach+.22,level+.04],[reach-.06,level+.04]],"#38434b","#27332e");
   oval(reach+.24,level-.02,.056+.045*k,.055+.032*k,"#ffe1a0");
  }else if(!zombie)oval(reach,level,.066,.07,"#ffdba2");
 }else if(action==="give"||action==="receive"||action==="help"||action==="work"||action==="speak"){
  const reach=.42+.20*k,level=action==="speak"?-.60-.20*k:-.60-.07*k;
  line([[.28,-.85],[.39,-.72],[reach,level]],face,.13);
  if(action==="give"||action==="receive")oval(reach,level,.10,.095,"#edd18b");
  if(action==="help"){line([[reach-.07,level],[reach+.07,level]],"#b2e8ca",.06);line([[reach,level-.07],[reach,level+.07]],"#b2e8ca",.06)}
 }
 if(action==="hit"||action==="changed"||reaction){
  oval(0,-.64,.27,.24,action==="changed"?"#dab6ff66":"#ffc86c55");
  line([[-.24,-.89],[-.39,-.96]],face,.13);
 }
}
// At a distant zoom, retain a readable animated silhouette without tracing
// facial/accessory details smaller than a pixel on large bounded worlds.
function drawDistantCharacter(ctx,x,y,s,e,role,color,pose){
 const g=gaitPose(role,pose),action=pose?.action; if(action)g.facing=pose.actionFacing??g.facing;
 const undead=role==="zombie"||role==="horde",robot=role==="robot",h=role==="horde"?1.2:1;
 s*=h;const xx=v=>x+v*s*g.facing,yy=v=>y+v*s;
 const skins=["#e6bd92","#bd865d","#8e6048"],skin=undead?"#9cb48b":robot?"#a5b8bf":role==="infected"?"#c2bc91":skins[(visualHash(e.id,2)>>>0)%3];
 const shirts={zombie:"#65785e",horde:"#433d54",infected:"#bd9259",survivor:"#43776d",guard:"#6a7585",medic:"#e7e6d8",farmer:"#d3a55d",merchant:"#ac6a52",worker:"#577c8b",robot:"#758994",mage:"#785aa0"};
 strokeLine(ctx,[[xx(-.15),yy(-.36+g.bob)],[xx(-.21+g.stride),yy(-g.liftA)]],"#394640",s*.16);
 strokeLine(ctx,[[xx(.15),yy(-.36+g.bob)],[xx(.21-g.stride),yy(-g.liftB)]],"#394640",s*.16);
 const arm=undead?.61:.39;
 strokeLine(ctx,[[xx(-arm-g.arm),yy(-.65+g.bob)],[x,yy(-.84+g.bob)],[xx(arm+g.arm),yy(-.65+g.bob)]],skin,s*.13);
 ctx.fillStyle=role==="guard"?guardUniform(color).shirt:Object.hasOwn(shirts,role)?shirts[role]:color;ctx.fillRect(x-s*.28,yy(-.96+g.bob),s*.56,s*.62);
 if(robot){ctx.fillStyle=skin;ctx.fillRect(x-s*.26,yy(-1.42+g.bob),s*.52,s*.44)}
 else ellipse(ctx,x,yy(-1.18+g.bob),s*.25,s*.28,skin);
 if(undead||role==="guard"||role==="farmer"||role==="mage"||role==="worker")
  ellipse(ctx,x,yy(-1.37+g.bob),s*(role==="farmer"||role==="mage"?.36:.26),s*.10,undead?"#465844":role==="guard"?guardUniform(color).cap:role==="mage"?"#785aa0":"#d3b76d");
 if(role==="guard")strokeLine(ctx,[[xx(-.18),yy(-.80)],[xx(.18),yy(-.80)]],color,s*.12);
 if(action==="attack"||action==="give"||action==="help")strokeLine(ctx,[[xx(.2),yy(-.79)],[xx(.67),yy(-.75)]],skin,s*.14);
 if(action==="hit")ellipse(ctx,x,yy(-.60),s*.26,s*.26,"#ffc86c66");
}
function drawAnimal(ctx,x,y,s,e,color,pose=null){
 const g=gaitPose("animal",pose),fur=["#9e7954","#bba37a","#69776e"][(visualHash(e.id,4)>>>0)%3],xx=v=>x+v*s*g.facing,yy=v=>y+v*s;
 for(const [i,dx] of [-.33,-.06,.22,.42].entries()){
  const a=i%2===0;strokeLine(ctx,[[xx(dx),yy(-.43+g.bob)],[xx(dx+(a?g.stride:-g.stride)),yy(-(a?g.liftA:g.liftB))]],"#594e42",s*.10);
 }
 ellipse(ctx,x,yy(-.50+g.bob),s*.48,s*.27,fur);ellipse(ctx,xx(.43),yy(-.73+g.bob),s*.23,s*.24,fur);
 poly(ctx,[[xx(.29),yy(-.87+g.bob)],[xx(.34),yy(-1.12+g.bob)],[xx(.47),yy(-.87+g.bob)]],fur,"#594e42");
 ellipse(ctx,xx(.52),yy(-.75+g.bob),s*.035,s*.035,"#332d27");strokeLine(ctx,[[xx(-.40),yy(-.62+g.bob)],[xx(-.66),yy(-.78+g.arm)]],fur,s*.11);
 ellipse(ctx,xx(.04),yy(-.53+g.bob),s*.14,s*.11,color);
}
function drawObject(ctx,x,y,s,role,color){
 if(role==="cache"){
  poly(ctx,[[x-s*.54,y-s*.4],[x,y-s*.63],[x+s*.54,y-s*.4],[x,y-s*.15]],"#bba271","#675339");poly(ctx,[[x-s*.54,y-s*.4],[x,y-s*.15],[x,y+s*.10],[x-s*.54,y-s*.15]],"#856741");poly(ctx,[[x,y-s*.15],[x+s*.54,y-s*.4],[x+s*.54,y-s*.15],[x,y+s*.10]],"#6c5036");strokeLine(ctx,[[x-s*.26,y-s*.52],[x+s*.27,y-s*.27],[x+s*.27,y-s*.02]],"#e1c391",s*.08);ellipse(ctx,x,y-s*.08,s*.06,s*.04,"#dbbe80");return
 }
 if(role==="request"){
  strokeLine(ctx,[[x,y],[x,y-s*1.22]],"#ddd4af",s*.08);poly(ctx,[[x,y-s*1.24],[x+s*.48,y-s*1.10],[x,y-s*.88]],"#efc85b","#705a37");ellipse(ctx,x,y,s*.25,s*.1,"#d1b262");return
 }
 if(role==="vehicle"){
  ellipse(ctx,x-s*.30,y,s*.17,s*.12,"#263a3d");ellipse(ctx,x+s*.32,y,s*.17,s*.12,"#263a3d");poly(ctx,[[x-s*.68,y-s*.36],[x-s*.20,y-s*.75],[x+s*.34,y-s*.72],[x+s*.66,y-s*.38],[x+s*.61,y-s*.10],[x-s*.62,y-s*.1]],color,"#40514e");poly(ctx,[[x-s*.16,y-s*.70],[x+s*.25,y-s*.68],[x+s*.43,y-s*.39],[x-s*.37,y-s*.4]],"#344f5b");return
 }
 if(role==="crystal"){
  poly(ctx,[[x,y-s*1.04],[x+s*.28,y-s*.53],[x+s*.16,y-s*.08],[x-s*.16,y-s*.08],[x-s*.28,y-s*.53]],color,"#415650");poly(ctx,[[x,y-s*1.04],[x,y-s*.08],[x-s*.28,y-s*.53]],"#fff8d580");return
 }
 poly(ctx,[[x,y-s*.86],[x+s*.27,y-s*.44],[x,y-s*.06],[x-s*.27,y-s*.44]],color,"#344b3e");poly(ctx,[[x,y-s*.86],[x,y-s*.06],[x-s*.27,y-s*.44]],"#ffffff38");
}
const characterRoles=new Set(["civilian","survivor","infected","zombie","horde","farmer","merchant","guard","medic","worker","robot","mage","mobile"]);
function countBadge(ctx,x,y,count,s){
 const text="×"+count;ctx.font="bold "+Math.max(10,Math.min(17,s*.75))+"px sans-serif";
 const width=ctx.measureText(text).width+8,height=Math.max(14,Math.min(21,s*.95));
 ctx.fillStyle="#24382f";ctx.fillRect(x-width/2,y-height/2,width,height);
 ctx.fillStyle="#fff4d4";ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillText(text,x,y);
 ctx.textAlign="start";ctx.textBaseline="alphabetic";
}
// Scenic geography is derived from the immutable pack and initial world seed.
// It is deliberately presentation-only: no inferred tile blocks locomotion.
const terrainThemes={
 auto:{label:"Automatic"},
 village:{label:"Farming countryside",sky:["#4a6550","#1c3528"],ground:["#97ac60","#829b50","#72904e","#b0ae69"],road:["#c5a473","#b89464"],edge:["#675738","#4e432f"],accent:"#c9d891",kind:"trail",decor:"tree"},
 forest:{label:"Woodland wilderness",sky:["#35594b","#142d29"],ground:["#6d914e","#527849","#406648","#83a453"],road:["#9e8867","#897655"],edge:["#405135","#293e31"],accent:"#a8c480",kind:"trail",decor:"pine"},
 war:{label:"War-torn settlement",sky:["#514b42","#292d2d"],ground:["#8f8875","#77786b","#a09a84","#6b7669"],road:["#525b5a","#5d6460"],edge:["#5a5549","#3c413e"],accent:"#c1ad8b",kind:"blocks",decor:"ruin"},
 outbreak:{label:"Overgrown abandoned city",sky:["#40574c","#1d3434"],ground:["#6e8564","#848779","#556f59","#9a9b84"],road:["#555e5c","#626b62"],edge:["#47534a","#303f38"],accent:"#9cac78",kind:"blocks",decor:"ruin"},
 city:{label:"Urban district",sky:["#435b66","#20313c"],ground:["#89959b","#a3a9ab","#75868a","#9daab0"],road:["#505f66","#596974"],edge:["#57656d","#3d4b52"],accent:"#d4d6c9",kind:"blocks",decor:"plaza"},
 desert:{label:"Desert frontier",sky:["#907554","#493a32"],ground:["#c4a275","#d2b17e","#b48f61","#e0c38f"],road:["#aa865e","#b69367"],edge:["#9a714b","#79583c"],accent:"#e7cf9a",kind:"trail",decor:"desert"},
 tundra:{label:"Snowbound frontier",sky:["#68838e","#354d5b"],ground:["#c9d9d9","#b2c8cd","#9dbbbc","#e0e6de"],road:["#8b9fa6","#9aadb0"],edge:["#829ba6","#637b85"],accent:"#f2f7f3",kind:"trail",decor:"snow"},
 arcane:{label:"Crystal valley",sky:["#484765","#22293f"],ground:["#6c6e8b","#657b88","#8b789b","#56677a"],road:["#b4a2b0","#968ba2"],edge:["#59536d","#3c455d"],accent:"#b9eee4",kind:"trail",decor:"crystal"},
 space:{label:"Orbital / robotic colony",sky:["#283b4c","#111c30"],ground:["#536773","#465964","#617987","#3d515e"],road:["#829eac","#7894a1"],edge:["#354d5e","#293b4d"],accent:"#75d9dc",kind:"station",decor:"tech"}
};
function themeWords(text){
 const words=new Set(String(text).toLowerCase().match(/[a-z0-9]+/g)||[]);
 for(const word of [...words])if(word.length>3&&word.endsWith("s"))words.add(word.slice(0,-1));
 return words;
}
function resolveMapTheme(spec,override="auto"){
 if(override!=="auto"&&Object.hasOwn(terrainThemes,override))return override;
 function classify(words){
  const has=(...tokens)=>tokens.some(t=>words.has(t));
  // Strong explicit setting cues win over ordinary occupational terms.
  if(has("snow","snowbound","arctic","tundra","ice","frozen","winter","glacier"))return "tundra";
  if(has("desert","dune","sand","sahara","oasis","arid"))return "desert";
  if(has("space","orbital","starship","spaceship","mars","lunar","cyberpunk","robot","android","drone","automaton","robotic"))return "space";
  if(has("zombie","infected","undead","outbreak","apocalypse","quarantine","horde"))return "outbreak";
  if(has("war","warfare","battlefield","soldier","military","army","refugee","coalition"))return "war";
  if(has("crystal","magic","mage","wizard","arcane","enchanted","lantern","beacon","sorcerer"))return "arcane";
  if(has("city","urban","metropolis","district","police","hospital","subway"))return "city";
  if(has("farm","farmer","farming","crop","grain","harvest","market","orchard","village","countryside","meadow"))return "village";
  if(has("forest","woodland","wildlife","woods","jungle","wolf","ranger","wilderness","animal"))return "forest";
  return null;
 }
 return classify(themeWords(spec.name))||classify(themeWords(spec.types.map(t=>t.id+" "+t.label).join(" ")))||"forest";
}
function textHash(text){
 let h=2166136261;for(let i=0;i<text.length;i++)h=Math.imul(h^text.charCodeAt(i),16777619);return h>>>0;
}
function terrainHash(x,y,salt){
 let h=(Math.imul(x+101,0x45d9f3b)^Math.imul(y+131,0x119de1f3)^salt)>>>0;
 h=Math.imul(h^(h>>>16),0x45d9f3b);h=Math.imul(h^(h>>>16),0x45d9f3b);return (h^(h>>>16))>>>0;
}
function terrainNoise(x,y,seed,block){
 const a=Math.floor(x/block),b=Math.floor(y/block),u=(x%block)/block,v=(y%block)/block;
 const n=(i,j)=>terrainHash(i,j,seed)/4294967295;
 return (1-v)*((1-u)*n(a,b)+u*n(a+1,b))+v*((1-u)*n(a,b+1)+u*n(a+1,b+1));
}
let terrainCache=null;
function buildTerrain(w,override="auto"){
 const spec=w.spec,nx=spec.width,ny=spec.height,theme=resolveMapTheme(spec,override),style=terrainThemes[theme];
 const key=JSON.stringify([String(w.map_seed??w.seed??"0"),spec.name,nx,ny,spec.types.map(t=>[t.id,t.label]),spec.groups,theme,...(spec.terrain?[spec.terrain]:[])]);
 if(terrainCache?.key===key)return terrainCache.value;
 const seed=textHash(key),roads=new Set(),anchors=[],groups=spec.groups||[],typeRoles=new Map(spec.types.map(t=>[t.id,appearanceFor(t,false,new Map())]));
 const pos=(x,y)=>x+","+y,inside=(x,y)=>x>=0&&x<nx&&y>=0&&y<ny;
 const road=(x,y)=>{if(inside(x,y))roads.add(pos(x,y))};
 // Real initial stationary locations are visual landmarks. When no landmarks
 // exist, seeded scenic waypoints produce trails without changing entity state.
 for(const g of groups)if(["market","building","field","cache","crystal"].includes(typeRoles.get(g.type)))anchors.push([g.x,g.y]);
 const rand=(a,b,span)=>terrainHash(a,b,seed)%Math.max(1,span);
 if(style.kind==="blocks"){
  const gx=Math.max(4,Math.round(nx/4)+rand(0,1,3)-1),gy=Math.max(4,Math.round(ny/4)+rand(1,0,3)-1);
  const ox=rand(2,3,gx),oy=rand(3,2,gy);
  for(let x=0;x<nx;x++)for(let y=0;y<ny;y++)if((x+ox)%gx===0||(y+oy)%gy===0)road(x,y);
  // A small seeded civic plaza where two roads meet, not a gameplay zone.
  const px=Math.max(1,Math.min(nx-2,gx-ox+gx)),py=Math.max(1,Math.min(ny-2,gy-oy+gy));
  if(nx>=8&&ny>=8)for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++)road(px+dx,py+dy);
 }else{
  if(anchors.length<2){
   anchors.push([Math.floor(nx*.15)+rand(9,1,Math.max(1,Math.floor(nx*.18))),Math.floor(ny*.22)],
                [Math.floor(nx*.70),Math.floor(ny*.63)+rand(3,8,Math.max(1,Math.floor(ny*.16)))],
                [Math.floor(nx*.4),Math.floor(ny*.75)]);
  }
  // Nearest-neighbor links to already-connected anchors; bend direction is
  // deterministic. Bound at 32 authored groups + three waypoints.
  const unique=[...new Map(anchors.map(p=>[pos(...p),p])).values()].sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
  const line=(a,b)=>{
   let [x,y]=a;const alongX=rand(x+b[0],y+b[1],2)===0;
   road(x,y);
   const goX=()=>{while(x!==b[0]){x+=Math.sign(b[0]-x);road(x,y)}};
   const goY=()=>{while(y!==b[1]){y+=Math.sign(b[1]-y);road(x,y)}};
   if(alongX){goX();goY()}else{goY();goX()}
  };
  for(let i=1;i<unique.length;i++){
   let best=0,dist=Infinity;for(let j=0;j<i;j++){const d=Math.abs(unique[i][0]-unique[j][0])+Math.abs(unique[i][1]-unique[j][1]);if(d<dist){dist=d;best=j}}
   line(unique[best],unique[i]);
  }
  if(style.kind==="station"){
   const cx=Math.max(0,Math.min(nx-1,Math.floor(nx*.5)+rand(7,4,3)-1));
   for(let y=0;y<ny;y++)road(cx,y);
  }
 }
 const blocked=new Set((spec.terrain?.blocked||[]).map(p=>pos(...p)));
 if(spec.terrain){roads.clear();for(const p of spec.terrain.roads)roads.add(pos(...p))}
 const anchorCells=new Set(groups.map(g=>pos(g.x,g.y))),tiles=new Array(nx*ny);
 for(let x=0;x<nx;x++)for(let y=0;y<ny;y++){
  const h=terrainHash(x,y,seed),region=terrainNoise(x,y,seed,Math.max(3,Math.round(Math.min(nx,ny)/5))),onRoad=roads.has(pos(x,y));
  const patch=Math.min(3,Math.floor(region*4)),ground=(h%7===0?(patch+1)%4:patch);
  let prop="";
  if(!onRoad&&!anchorCells.has(pos(x,y))){
   if(style.decor==="tree"){if(h%19===0)prop="tree";else if(h%13===0)prop="shrub"}
   else if(style.decor==="pine"){if(region>.42&&h%9===0)prop="pine";else if(h%21===0)prop="rock"}
   else if(style.decor==="ruin"){if(x%2===0&&y%2===0&&h%3===0)prop="ruin";else if(h%11===0)prop=theme==="outbreak"&&region>.5?"tree":"rubble"}
   else if(style.decor==="plaza"){if(x%2===0&&y%2===0&&h%3===0)prop="block";else if(h%19===0)prop="shrub"}
   else if(style.decor==="desert"){if(h%23===0)prop="cactus";else if(h%15===0)prop="rock"}
   else if(style.decor==="snow"){if(h%16===0)prop="snowpine";else if(h%23===0)prop="rock"}
   else if(style.decor==="crystal"){if(region>.42&&h%13===0)prop="crystal";else if(h%19===0)prop="rock"}
   else if(style.decor==="tech"){if(x%2===0&&y%2===0&&h%4===0)prop="tech";else if(h%17===0)prop="vent"}
  }
  const impassable=blocked.has(pos(x,y));if(spec.terrain)prop=impassable?"rock":(prop==="shrub"?"shrub":"");
  tiles[x*ny+y]={road:onRoad,ground,prop,h,region,blocked:impassable};
 }
 const value={theme,seed,tiles,style};terrainCache={key,value};return value;
}
function drawScenery(ctx,sx,sy,s,tile,theme,style){
 const h=tile.h,prop=tile.prop;
 const shape=(pts,c,edge)=>poly(ctx,pts.map(([x,y])=>[sx+x*s,sy+y*s]),c,edge);
 const oval=(x,y,rx,ry,c)=>ellipse(ctx,sx+x*s,sy+y*s,rx*s,ry*s,c);
 if(prop==="tree"){
  shape([[-.08,0],[.08,0],[.04,-.84],[-.05,-.84]],"#77583a");
  const colors=theme==="outbreak"?["#496358","#627b60","#789070","#92a27b"]:["#456c3c","#5b823f","#719449","#9eb967"];
  for(const [dx,dy,r,c] of [[0,-.9,.46,0],[-.34,-.96,.31,1],[.33,-.95,.32,0],[.05,-1.23,.4,2],[-.16,-1.37,.3,3],[.28,-1.24,.30,2]])oval(dx,dy,r,r*.81,colors[c]);
 }else if(prop==="pine"||prop==="snowpine"){
  shape([[-.07,0],[.07,0],[.04,-.94],[-.04,-.94]],"#6f5944");
  for(const [y,r,c] of [[-.35,.48,"#3d6656"],[-.67,.40,"#517a62"],[-.99,.30,"#668c73"]]){
   shape([[-r,y],[0,y-.65],[r,y],[0,y+.18]],c);
   if(prop==="snowpine")shape([[-r*.64,y-.19],[0,y-.65],[r*.64,y-.19],[0,y-.05]],"#d8e7e2");
  }
 }else if(prop==="ruin"||prop==="block"){
  const a=.62,b=.29,tall=.72+(h%4)*.16,ruined=prop==="ruin";
  const left=ruined?"#8c8c80":"#a0aeb3",right=ruined?"#626b65":"#697d86",top=ruined?"#b0aa97":"#bac6c7";
  shape([[-a,-b],[0,0],[0,-tall],[-a,-b-tall]],left);
  shape([[0,0],[a,-b],[a,-b-tall],[0,-tall]],right);
  shape([[-a,-b-tall],[0,-tall],[a,-b-tall],[0,-2*b-tall]],top);
  if(ruined){
   shape([[-.34,-b-tall],[0,-tall+.18],[.18,-b-tall],[0,-b-tall-.17]],"#464e49");
   shape([[.10,-tall+.11],[.32,-tall+.01],[.35,-.40],[.10,-.29]],"#3a4744");
   shape([[-.50,-.49],[-.32,-.43],[-.30,-.71],[-.48,-.75]],"#454b45");
   for(let i=0;i<4;i++)oval((i-1.5)*.18,.08+(i%2)*.06,.11,.055,"#9e957f");
  }else{
   for(let i=0;i<2;i++)for(let j=0;j<2;j++)shape([[-.50+i*.22,-.27-j*.30],[-.34+i*.22,-.20-j*.30],[-.34+i*.22,-.36-j*.30],[-.50+i*.22,-.43-j*.30]],"#4c6572");
  }
 }else if(prop==="crystal"){
  for(const [dx,y,r] of [[-.23,-.02,.65],[.06,.02,1.0],[.30,.03,.58]])shape([[dx-.13,y],[dx+.13,y],[dx+.19,y-r*.54],[dx,y-r],[dx-.18,y-r*.52]],dx===.06?"#88dbdb":"#bca0d1","#496a85");
 }else if(prop==="tech"){
  shape([[-.49,-.25],[0,.02],[.49,-.25],[0,-.51]],"#8199a1","#415663");
  shape([[-.49,-.25],[0,.02],[0,-.57],[-.49,-.81]],"#516d7b");
  shape([[0,.02],[.49,-.25],[.49,-.81],[0,-.57]],"#3b5366");
  shape([[-.49,-.81],[0,-.57],[.49,-.81],[0,-1.06]],"#a8c1c7");
  shape([[-.20,-.68],[-.03,-.59],[-.03,-.76],[-.20,-.85]],"#7ceedf");
 }else if(prop==="cactus"){
  strokeLine(ctx,[[sx,sy],[sx,sy-s*.9]],"#658251",s*.17);
  strokeLine(ctx,[[sx,sy-s*.38],[sx-s*.25,sy-s*.48],[sx-s*.25,sy-s*.68]],"#72915d",s*.12);
  strokeLine(ctx,[[sx,sy-s*.57],[sx+s*.22,sy-s*.67],[sx+s*.22,sy-s*.83]],"#72915d",s*.12);
 }else if(prop==="shrub"){
  for(const [x,y,r] of [[-.2,-.18,.28],[.18,-.16,.25],[0,-.30,.3]])oval(x,y,r,r*.67,"#709464");
 }else{
  // Rubble, rocks and vents remain low and unobtrusive.
  const rock=prop==="vent"?"#8faab1":theme==="tundra"?"#a8b9bc":theme==="desert"?"#a98560":"#827f72";
  for(let i=0;i<3;i++){const x=(i-1)*.22,y=(i%2)*.10;shape([[x-.18,y],[x,y+.08],[x+.18,y],[x+.09,y-.21],[x-.12,y-.18]],rock,"#52605a")}
 }
}
// Cached static ground; one canvas only, invalidated by terrain, viewport,
// zoom or camera focus. The moving sprites are depth-sorted each frame.
let groundCache=null;
function groundLayer(terrain,W,H,nx,ny,scale,th,tw,cx,cy,p){
 if(groundCache&&groundCache.terrain===terrain&&groundCache.W===W&&groundCache.H===H&&groundCache.scale===scale&&groundCache.cx===cx&&groundCache.cy===cy)return groundCache;
 const canvas=document.createElement("canvas");canvas.width=W;canvas.height=H;
 const ctx=canvas.getContext("2d"),style=terrain.style,theme=terrain.theme;
 const grad=ctx.createLinearGradient(0,0,0,H);grad.addColorStop(0,style.sky[0]);grad.addColorStop(1,style.sky[1]);ctx.fillStyle=grad;ctx.fillRect(0,0,W,H);
 const scenery=[];
 for(let x=0;x<nx;x++)for(let y=0;y<ny;y++){
  const [sx,sy]=p(x+.5,y+.5);if(sx<-tw||sx>W+tw||sy<-th||sy>H+th)continue;
  const tile=terrain.tiles[x*ny+y],h=tile.h,onPath=tile.road;
  const diamond=[[sx,sy-th/2],[sx+scale,sy],[sx,sy+th/2],[sx-scale,sy]];
  if(x===nx-1)poly(ctx,[[sx+scale,sy],[sx,sy+th/2],[sx,sy+th/2+scale*.65],[sx+scale,sy+scale*.65]],style.edge[0]);
  if(y===ny-1)poly(ctx,[[sx-scale,sy],[sx,sy+th/2],[sx,sy+th/2+scale*.65],[sx-scale,sy+scale*.65]],style.edge[1]);
  poly(ctx,diamond,tile.blocked?"#4b4d4a":onPath?style.road[h%2]:style.ground[tile.ground],tile.blocked?"#e3a66e":undefined);
  if(scale>=4){
   if(style.kind==="station"){
    // Panel seams and illuminated guidance stripes.
    poly(ctx,diamond,"#00000000","#243b4b55");
    if(onPath&&h%3===0)strokeLine(ctx,[[sx-scale*.22,sy+th*.12],[sx+scale*.22,sy-th*.10]],style.accent,scale*.055);
   }else if(style.kind==="blocks"){
    if(onPath&&h%3===0)strokeLine(ctx,[[sx-scale*.19,sy-th*.1],[sx+scale*.19,sy+th*.1]],"#d9d4b277",scale*.045);
    if(!onPath&&h%6===0){strokeLine(ctx,[[sx-scale*.38,sy],[sx-scale*.1,sy+th*.13],[sx+scale*.1,sy-th*.08],[sx+scale*.36,sy]],"#35453a65",scale*.04);if(theme==="outbreak")ellipse(ctx,sx+scale*.12,sy+th*.08,scale*.15,scale*.06,"#91ad6d")}
   }else if(!onPath&&h%3===0){
    for(let i=0;i<3;i++){const a=((terrainHash(x,y,terrain.seed+i)>>>0)%11-5)*scale*.09,yy=sy+(i-1)*scale*.11;
     if(["village","forest"].includes(theme))strokeLine(ctx,[[sx+a-scale*.07,yy-scale*.09],[sx+a,yy+scale*.1],[sx+a+scale*.10,yy-scale*.07]],style.accent,scale*.025);
     else ellipse(ctx,sx+a,yy,scale*.075,scale*.035,style.accent);
    }
   }else if(onPath&&h%5===0)ellipse(ctx,sx+scale*.17,sy-scale*.1,scale*.045,scale*.025,style.edge[0]);
  }
  if(tile.prop&&scale>=4)scenery.push({x:x+.5,y:y+.5,scenery:tile,id:h,cell:x+","+y});
 }
 groundCache={terrain,W,H,scale,cx,cy,canvas,scenery};return groundCache;
}
function isoMap(ctx,w,zoom,focus,override="auto",motions=new Map(),now=0,cues=[]){
 const {width:W,height:H}=ctx.canvas,nx=w.spec.width,ny=w.spec.height;
 const scale=Math.min((W-56)/(nx+ny),(H-106)/((nx+ny)*.51))*zoom,tw=2*scale,th=scale*1.02;
 const cx=focus?.x??nx/2,cy=focus?.y??ny/2;
 const p=(x,y)=>[W/2+(x-y-cx+cy)*scale,H/2+(x+y-cx-cy)*th/2+22];
 const terrain=buildTerrain(w,override),style=terrain.style,theme=terrain.theme;
 const ground=groundLayer(terrain,W,H,nx,ny,scale,th,tw,cx,cy,p);ctx.drawImage(ground.canvas,0,0);
 const occupied=new Map(),poses=new Map(),covered=new Set();
 for(const e of w.entities){
  const k=e.x+","+e.y,pose=motionSample(e,motions,now);poses.set(e.id,pose);
  if(!occupied.has(k))occupied.set(k,[]);occupied.get(k).push(e);
  covered.add(k);covered.add(Math.floor(pose.x+.5)+","+Math.floor(pose.y+.5));
 }
 const sprites=ground.scenery.filter(prop=>!covered.has(prop.cell)),mobile=movementTypes(w.spec),appearances=new Map(w.spec.types.map(t=>[t.id,appearanceFor(t,mobile.has(t.id))]));
 const badges=[],actions=activityPoses(cues,now,p,new Map(w.entities.map(e=>[e.id,e]))),anchors=new Map();
 for(const items of occupied.values()){
  if(items.length>3){const [x,y]=p(items[0].x+.5,items[0].y+.5);badges.push([x,y+Math.max(3,scale)*.25,items.length])}
  for(const {entity:e,dx,dy} of cellSlots(items,poses,actions,appearances,selected)){
   const pose=poses.get(e.id),action=currentActivity(e,actions);
   const px=pose.x+.5+dx,py=pose.y+.5+dy;
   const [ax,ay]=p(px,py);anchors.set(e.id,{cellX:e.x,cellY:e.y,x:ax,y:ay});
   sprites.push({...e,x:px,y:py,pose:action?{...pose,action:action.action,strength:action.strength,actionFacing:action.facing,reactionStrength:action.reactionStrength}:pose});
  }
 }
 // Show the selected agent's last authored destination, not an invented
 // path. Omit the indicator if the destination is absent or incompatible.
 const goal=w.minds?.find(m=>m.id===selected)?.goal;
 if(w.spec.terrain){
  const route=selectedRoute?.entity===selected&&selectedRoute?.revision===state?.revision?selectedRoute.cells:[];
  if(route?.length>1){ctx.save();ctx.setLineDash([5,4]);strokeLine(ctx,route.map(([x,y])=>p(x+.5,y+.5)),"#f3e69f",2.5);ctx.restore()}
 }else if(goal?.target){
  const actor=w.entities.find(e=>e.id===selected),target=w.entities.find(e=>e.id===goal.target);
  const rule=w.spec.rules.find(r=>r.id===goal.rule);
  if(actor&&target&&rule?.actor===actor.type&&rule.target===target.type){
   const [ax,ay]=p(actor.x+.5,actor.y+.5),[bx,by]=p(target.x+.5,target.y+.5);
   ctx.save();ctx.setLineDash([5,5]);strokeLine(ctx,[[ax,ay],[bx,by]],"#e8f4be",2);ctx.setLineDash([]);
   ctx.strokeStyle="#e8f4be";ctx.lineWidth=2;ctx.beginPath();ctx.ellipse(bx,by,Math.max(5,scale*.5),Math.max(3,scale*.23),0,0,Math.PI*2);ctx.stroke();ctx.restore();
  }
 }
  sprites.sort((a,b)=>(a.x+a.y)-(b.x+b.y)||a.x-b.x||a.id-b.id);
 const s=Math.max(3,scale),roof=["#965048","#397e88","#c29951","#68568a","#507a52"];
 for(const e of sprites){
  const [sx,sy]=p(e.x,e.y);if(sx<-s*3||sx>W+s*3||sy<-s*3||sy>H+s*3)continue;
  ellipse(ctx,sx,sy+s*.07,s*.43,s*.19,"#2c3c2c55");
  if(e.scenery){drawScenery(ctx,sx,sy,s,e.scenery,theme,style);continue}
  const color=palette[w.spec.types.findIndex(t=>t.id===e.type)%palette.length],role=appearances.get(e.type)||"unknown";
  if(e.id===selected){ellipse(ctx,sx,sy+s*.1,s*.56,s*.24,"#f2e396");ellipse(ctx,sx,sy+s*.1,s*.43,s*.15,"#557247")}
  const objectActive=e.pose.action&&!characterRoles.has(role)&&role!=="animal";
  if(objectActive){
   const k=e.pose.strength,ink=e.pose.action==="help"||e.pose.action==="rest"?"#8ff0bd":"#f0d17f";
   ellipse(ctx,sx,sy+s*.07,s*(.65+.12*k),s*(.30+.07*k),ink+"55");
   ctx.save();ctx.strokeStyle=ink;ctx.lineWidth=Math.max(1,s*.055);ctx.beginPath();ctx.ellipse(sx,sy+s*.06,s*(.58+.12*k),s*(.26+.07*k),0,0,Math.PI*2);ctx.stroke();ctx.restore();
  }
  if(role==="market"){
   // Open timber stall, striped original fabric and produce boxes.
   const c=roof[(visualHash(e.id,0)>>>0)%roof.length],a=s*.81,b=s*.38,h=s*1.06;
   const A=[sx-a,sy-b],B=[sx,sy],C=[sx+a,sy-b],D=[sx,sy-b*2];
   poly(ctx,[A,B,[sx,sy-s*.45],[sx-a,sy-b-s*.45]],"#986b40");
   poly(ctx,[B,C,[sx+a,sy-b-s*.45],[sx,sy-s*.45]],"#775031");
   poly(ctx,[[sx-a,sy-b-s*.45],[sx,sy-s*.45],[sx+a,sy-b-s*.45],[sx,sy-b*2-s*.45]],"#c49a65");
   for(let i=0;i<3;i++){const px=sx+(i-1)*s*.43,py=sy-s*.46-Math.abs(i-1)*s*.18;poly(ctx,[[px-s*.19,py],[px,py+s*.09],[px+s*.19,py],[px,py-s*.09]],"#60482e");for(let j=0;j<4;j++)ellipse(ctx,px+(j%2-.5)*s*.12,py+(Math.floor(j/2)-.5)*s*.075,s*.065,s*.05,["#d7a54c","#b86d4f","#8eae69"][i])}
   ctx.strokeStyle="#754e30";ctx.lineWidth=Math.max(1,s*.06);ctx.beginPath();for(const [px,py] of [A,B,C,D]){ctx.moveTo(px,py-s*.25);ctx.lineTo(px,py-h)}ctx.stroke();
   const L=[sx-a*1.08,sy-b-h],F=[sx,sy-h+s*.02],R=[sx+a*1.08,sy-b-h],K=[sx,sy-b*2-h-s*.36];
   poly(ctx,[L,F,R,K],c);
   for(let i=0;i<4;i++){const a0=i/4,a1=(i+.43)/4;
    const mix=(u,v,k)=>[u[0]+(v[0]-u[0])*k,u[1]+(v[1]-u[1])*k];
    poly(ctx,[mix(L,F,a0),mix(L,F,a1),mix(K,R,a1),mix(K,R,a0)],"#e5cda085")}
   poly(ctx,[L,F,[F[0],F[1]+s*.17],[L[0],L[1]+s*.17]],"#c3a373");
   poly(ctx,[F,R,[R[0],R[1]+s*.17],[F[0],F[1]+s*.17]],c);
  }else if(role==="building"&&["war","outbreak","city","space","arcane","tundra"].includes(theme)){
   const colors=theme==="space"?["#93aeb8","#546f7f","#c0d4d5"]:theme==="arcane"?["#8d829f","#655b80","#bbb1d0"]:theme==="tundra"?["#b4c4c8","#829ba4","#e4eeee"]:["#aaae9b","#737e76","#d0cdb9"];
   const a=s*.70,b=s*.34,h=s*.72;
   poly(ctx,[[sx-a,sy-b],[sx,sy],[sx,sy-h],[sx-a,sy-b-h]],colors[0],"#384844");
   poly(ctx,[[sx,sy],[sx+a,sy-b],[sx+a,sy-b-h],[sx,sy-h]],colors[1],"#384844");
   poly(ctx,[[sx-a,sy-b-h],[sx,sy-h],[sx+a,sy-b-h],[sx,sy-2*b-h]],colors[2],"#526663");
   poly(ctx,[[sx-s*.18,sy-s*.15],[sx+s*.10,sy-s*.01],[sx+s*.10,sy-s*.56],[sx-s*.18,sy-s*.67]],"#354a4d");
   if(theme==="space"||theme==="arcane")ellipse(ctx,sx,sy-b-h,s*.18,s*.09,style.accent);
   else poly(ctx,[[sx+s*.20,sy-s*.13],[sx+s*.46,sy-s*.25],[sx+s*.46,sy-s*.45],[sx+s*.20,sy-s*.33]],"#40534c");
  }else if(role==="building"){
   const c=roof[(visualHash(e.id,0)>>>0)%roof.length],a=s*.63,b=s*.30,h=s*.76;
   poly(ctx,[[sx-a,sy-b],[sx,sy],[sx,sy-h],[sx-a,sy-b-h]],"#977452");
   poly(ctx,[[sx,sy],[sx+a,sy-b],[sx+a,sy-b-h],[sx,sy-h]],"#705239");
   poly(ctx,[[sx-a*1.13,sy-b-h],[sx,sy-h+s*.05],[sx+a*1.13,sy-b-h],[sx,sy-b*2-h-s*.34]],c);
   poly(ctx,[[sx-a*1.13,sy-b-h],[sx,sy-h+s*.05],[sx,sy-h+s*.18],[sx-a*1.13,sy-b-h+s*.14]],"#cdb88b");
   for(let i=0;i<3;i++)ellipse(ctx,sx+(i-1)*s*.22,sy-s*.16,s*.095,s*.075,["#e0b952","#8ab05c","#cb7252"][i]);
  }else if(role==="field"){
   poly(ctx,[[sx,sy-s*.32],[sx+s*.7,sy],[sx,sy+s*.32],[sx-s*.7,sy]],"#735238");
   for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){const xx=sx+(i-j)*s*.19,yy=sy+(i+j)*s*.10;ellipse(ctx,xx,yy-s*.08,s*.09,s*.16,"#bdd368")}
  }else if(characterRoles.has(role)){
   if(s<8)drawDistantCharacter(ctx,sx,sy,s,e,role,color,e.pose);
   else drawCharacter(ctx,sx,sy,s,e,role,color,e.pose);
  }else if(role==="animal"){
   drawAnimal(ctx,sx,sy,s,e,color,e.pose);
  }else{
   if(role==="vehicle"&&e.pose.facing<0){ctx.save();ctx.translate(sx,sy);ctx.scale(-1,1);drawObject(ctx,0,0,s,role,color);ctx.restore()}
   else drawObject(ctx,sx,sy,s,role,color);
  }
 }
 // Clock lighting is visual only; movement, resources, visibility and AI
 // decisions still follow the validated mechanics, not canvas colors.
 if(Number.isInteger(w.summary.hour)){
  const hour=w.summary.hour,night=hour<5||hour>=20,dusk=hour<7||hour>=17;
  if(night||dusk){ctx.fillStyle=night?"#121c462e":"#bd784817";ctx.fillRect(0,0,W,H)}
 }
 for(const [x,y,count] of badges)countBadge(ctx,x,y,count,s);
 drawActivityCues(ctx,p,s,W,H,cues,now,anchors);
}
function motionEnabled(){return $("map-motion").value==="smooth"}
function motionActive(now){return [...mapMotion.values()].some(m=>now<m.start+MOTION_MS)||mapCues.some(c=>now<c.start+c.duration)}
function stopMapFrame(){if(mapFrame)cancelAnimationFrame(mapFrame);mapFrame=0}
function scheduleMapFrame(now){
 if(!mapFrame&&!document.hidden&&motionEnabled()&&$("map-view").value==="iso"&&motionActive(now))
  mapFrame=requestAnimationFrame(animateMap);
}
function animateMap(now){
 mapFrame=0;
 const w=state?.world;if(!w||document.hidden||!motionEnabled()||$("map-view").value!=="iso")return;
 const active=motionActive(now);
 if(!active||now-lastMapFrame>=FRAME_MS){paintMap(w,now);lastMapFrame=now}
 if(active)scheduleMapFrame(now);
}
function drawMap(w){
 stopMapFrame();
 const theme=$("map-theme").value; $("map-theme-label").textContent="Scenery: "+terrainThemes[resolveMapTheme(w.spec,theme)].label+" (visual only).";
 const now=performance.now();paintMap(w,now);lastMapFrame=now;scheduleMapFrame(now);
}
function paintMap(w,now){
 const canvas=$("map"),ctx=canvas.getContext("2d"),width=canvas.width,height=canvas.height;
 ctx.clearRect(0,0,width,height);
 if($("map-view").value==="iso"){isoMap(ctx,w,Number($("map-zoom").value),mapFocus,$("map-theme").value,motionEnabled()?mapMotion:new Map(),now,motionEnabled()?mapCues:[]);return}
 const dx=width/w.spec.width,dy=height/w.spec.height;
 ctx.fillStyle="#0b1713";ctx.fillRect(0,0,width,height);ctx.strokeStyle="#263b31";ctx.lineWidth=1;
 for(let x=0;x<=w.spec.width;x++){ctx.beginPath();ctx.moveTo(x*dx,0);ctx.lineTo(x*dx,height);ctx.stroke()}
 for(let y=0;y<=w.spec.height;y++){ctx.beginPath();ctx.moveTo(0,y*dy);ctx.lineTo(width,y*dy);ctx.stroke()}
 if(w.spec.terrain){
  for(const [x,y] of w.spec.terrain.roads){ctx.fillStyle="#7c714e";ctx.fillRect(x*dx+1,y*dy+1,Math.max(1,dx-2),Math.max(1,dy-2))}
  for(const [x,y] of w.spec.terrain.blocked){ctx.fillStyle="#4b4d4a";ctx.fillRect(x*dx,y*dy,dx,dy);ctx.strokeStyle="#e3a66e";ctx.strokeRect(x*dx+.5,y*dy+.5,dx-1,dy-1)}
  const route=selectedRoute?.entity===selected&&selectedRoute?.revision===state?.revision?selectedRoute.cells:[];
  if(route?.length>1)strokeLine(ctx,route.map(([x,y])=>[(x+.5)*dx,(y+.5)*dy]),"#f3e69f",2.5);
 }
 const counts=new Map();
 for(const e of w.entities){const color=palette[w.spec.types.findIndex(t=>t.id===e.type)%palette.length];ellipse(ctx,(e.x+.5)*dx,(e.y+.5)*dy,Math.max(2,Math.min(dx,dy)*.27),Math.max(2,Math.min(dx,dy)*.27),color);const key=e.x+","+e.y;counts.set(key,(counts.get(key)||0)+1)}
 if(Math.min(dx,dy)>=12)for(const [key,count] of counts)if(count>3){const [x,y]=key.split(",").map(Number);countBadge(ctx,(x+.5)*dx,(y+.5)*dy,count,Math.min(dx,dy)*.55)}
}

function clockText(stamp){return "Day "+stamp.day+(Number.isInteger(stamp.hour)?" · "+String(stamp.hour).padStart(2,"0")+":00":"")}
function scheduleText(spec,r){
 if(spec.schema<2)return "every "+r.interval+" day(s)";
 const activity=spec.activities?.find(a=>a.rule===r.id);
 if(activity?.hours)return activity.kind+" · every "+activity.hours+"h · "+String(activity.start).padStart(2,"0")+":00–"+String(activity.end).padStart(2,"0")+":00";
 const moving=spec.clock.movement.find(s=>s.rule===r.id);
 if(moving)return "every "+moving.hours+"h · "+String(moving.start).padStart(2,"0")+":00–"+String(moving.end).padStart(2,"0")+":00";
 const hour=spec.clock.daily.find(s=>s.rule===r.id)?.hour??0;
 return (activity?activity.kind+" · ":"")+"every "+r.interval+" day(s) at "+String(hour).padStart(2,"0")+":00";
}
function render(s){const previous=state;state=s;$("connection").textContent="Connected";$("author").hidden=!!s.world;$("dashboard").hidden=!s.world;
 if(s.job){const signature=JSON.stringify(s.job);
 if(signature!==lastJob){lastJob=signature;$("lab-summary").hidden=true;if(s.job.status==="pending")$("result").textContent="Working locally…";else if(s.job.status==="error"){if(["requirements","architect"].includes(s.job.op))$("architect-status").textContent=s.job.error;else $("result").textContent=s.job.error;}
 else {const r=s.job.result;if(["requirements","architect"].includes(s.job.op)){renderArchitect(s.job.op,r);$("result").textContent=""}else if(s.job.op==="lab"){renderLab(r);$("result").textContent="Multi-seed lab completed."}else {if(r.pack){$("pack").value=JSON.stringify(r.pack,null,2);$("editor").replaceChildren();if(r.backend==="native"&&typeof r.source==="string")$("prompt").value=r.source}$("result").textContent=JSON.stringify(r.pack?{...r,source:undefined,pack:"Pack available above"}:r,null,2)}}}}
 if(!s.world){refreshClockEditor();mapMotion.clear();mapCues=[];stopMapFrame();return}const w=s.world;
 const hourly=Number.isInteger(w.summary.hour);
 $("title").textContent=w.summary.name;$("day").textContent=clockText(w.summary)+(s.running?" · Running":" · Paused");
 $("step-hour").disabled=!hourly;$("clock-speed").disabled=!hourly;$("clock-speed").value=String(s.speed??1);
 if(displayedRevision===s.revision)return;
 mapMotion=nextMotion(previous?.world,w,mapMotion,performance.now(),motionEnabled()&&s.revision>displayedRevision&&!document.hidden);
 mapCues=nextActivityCues(previous?.world,w,mapCues,performance.now(),motionEnabled()&&s.revision>displayedRevision&&!document.hidden);
 displayedRevision=s.revision;
 const metrics=$("metrics");metrics.replaceChildren();for(const t of w.spec.types){const m=node("div",undefined,"metric");m.append(node("strong",w.summary.counts[t.id]||0),node("span",t.label));metrics.append(m)}
 const types=JSON.stringify(w.spec.types.map(x=>[x.id,x.label]));if(types!==filterTypes){filterTypes=types;$("filter").replaceChildren(new Option("All types",""),...w.spec.types.map(t=>new Option(t.label,t.id)));$("appearance-type").replaceChildren(...w.spec.types.map(t=>new Option(t.label,t.id)))}
 const exported=JSON.stringify(w.spec,null,2);if($("export").value!==exported)$("export").value=exported;
 drawMap(w);
 const mobile=movementTypes(w.spec);
 const populations=new Map(),cells=new Map(),peak=new Map();
 for(const e of w.entities)if(mobile.has(e.type)){populations.set(e.type,(populations.get(e.type)||0)+1);const key=e.type+","+e.x+","+e.y;const count=(cells.get(key)||0)+1;cells.set(key,count);peak.set(e.type,Math.max(peak.get(e.type)||0,count))}
 const crowded=[...peak].filter(([type,count])=>count>=4&&count*2>=populations.get(type));
 $("map-crowding").hidden=!crowded.length;
 $("map-crowding").textContent=crowded.length?"Current gathering: "+crowded.map(([type,count])=>count+" "+type+" on one tile").join("; ")+". Review if unintended.":"";
 refreshAppearance(w);
 $("events").replaceChildren(...w.events.slice().reverse().map(e=>node("p",clockText(e)+" · "+e.label+" · #"+e.actor+(e.target?" → #"+e.target:"")+" · event "+e.id+(e.parents.length?" ← "+e.parents.join(", "):""),"rule")));
 $("rules").replaceChildren(...w.spec.rules.map(r=>node("div",r.label+" · "+r.actor+(r.target?" → "+r.target:"")+" · priority "+r.priority+" · "+scheduleText(w.spec,r),"rule")));
 renderActivities(w);renderEntities();if(s.error)notice(s.error);
}
function contactText(a){
 const c=a.contact||{},parts=Object.entries(c).filter(([kind,count])=>count>0).map(([kind,count])=>count+" "+kind);
 return parts.length?"Earlier retained interactions with this entity: "+parts.join(" · "):"";
}
function renderActivities(w){
 $("interaction-panel").hidden=!Array.isArray(w.activities);
 if(!Array.isArray(w.activities))return;
 const rows=w.activities.slice().reverse().map(a=>{
  const item=node("div",undefined,"rule");item.append(node("strong",clockText(a)+" · "+a.detail));
  for(const line of a.dialogue)item.append(node("p",line.label+" #"+line.speaker+": "+line.text));
  const contact=contactText(a);if(contact)item.append(node("p",contact,"map-note"));
  return item;
 });
 $("interactions").replaceChildren(...(rows.length?rows:[node("p","No recorded interactions yet. Advance the clock to run eligible rules.")]));
}
function refreshAppearance(w){
 const mobile=movementTypes(w.spec);
 $("legend").replaceChildren(...w.spec.types.map((t,i)=>node("span","● "+t.label+" · "+appearanceStyles[appearanceFor(t,mobile.has(t.id))],"legend-"+i)));
 const t=w.spec.types.find(t=>t.id===$("appearance-type").value);if(!t)return;
 $("appearance-style").value=visualOverrides.get(t.id)||"auto";
 $("appearance-resolved").textContent="Current appearance: "+appearanceStyles[appearanceFor(t,mobile.has(t.id))]+".";
}
$("appearance-style").replaceChildren(...Object.entries(appearanceStyles).map(([id,label])=>new Option(label,id)));
$("appearance-type").addEventListener("change",()=>{if(state?.world)refreshAppearance(state.world)});
$("appearance-style").addEventListener("change",()=>{
 if(!state?.world)return;
 const type=$("appearance-type").value,choice=$("appearance-style").value;
 if(!state.world.spec.types.some(t=>t.id===type)||!Object.hasOwn(appearanceStyles,choice))return;
 if(choice==="auto")visualOverrides.delete(type);else visualOverrides.set(type,choice);
 refreshAppearance(state.world);drawMap(state.world);
});
function renderEntities(){if(!state?.world)return;const w=state.world,root=$("entities"),prior=document.activeElement?.dataset?.entity;root.replaceChildren();
 for(const e of w.entities.filter(e=>!$("filter").value||e.type===$("filter").value)){const b=node("button","#"+e.id+" "+e.type+" · ("+e.x+", "+e.y+")","record");b.dataset.entity=e.id;b.onclick=()=>{selected=e.id;$("appearance-type").value=e.type;refreshAppearance(w);detail();drawMap(w)};root.append(b);if(String(e.id)===prior)b.focus({preventScroll:true})}detail()}
let mindRequest="";
function mindList(id,items,empty){$(id).replaceChildren(...(items.length?items:[empty]).map(t=>node("li",t)))}
function mindTime(stamp){return clockText({day:Math.floor(stamp/24),hour:stamp%24})}
function entityName(w,id){const e=w.entities.find(x=>x.id===id);return e?(w.spec.types.find(t=>t.id===e.type)?.label||e.type)+" #"+id:id?"Former/unavailable #"+id:"None"}
function renderMind(e){
 const w=state?.world,m=w?.minds?.find(m=>m.id===e?.id);
 $("entity-mind").hidden=!m;
 if(!m){mindRequest="";selectedRoute=null;$("mind-route").hidden=true;return}
 const g=m.goal,r=w.spec.rules.find(r=>r.id===g.rule);
 $("mind-routine").textContent="Daily routine: "+m.routine+" · Shift offset "+m.shift+"h";
 $("mind-goal").textContent=(r?"Last movement decision: "+r.label+(g.target?" → "+entityName(w,g.target):"")+" · "+g.status:"Last movement decision: idle")+" · "+mindTime(g.stamp);
 mindList("mind-traits",Object.entries(m.traits).map(([k,v])=>k+" "+v+"/100"),"No traits");
 mindList("mind-attributes",Object.entries(e.attrs).map(([k,v])=>k+": "+v),"No authored attributes");
 const key=state.revision+":"+e.id;
 if(mindRequest===key)return;
 mindRequest=key;selectedRoute=null;$("mind-route").hidden=!w.spec.terrain;$("mind-route").textContent="Calculating route…";mindList("mind-relations",[],"Loading contacts…");mindList("mind-memory",[],"Loading memories…");
 $("mind-status").textContent="";
 api("mind",{revision:state.revision,entity:e.id}).then(result=>{
  if(mindRequest!==key||selected!==e.id||state.revision!==result.revision)return;
  const profile=result.mind;
  if(profile.route){
   selectedRoute={entity:e.id,revision:result.revision,cells:profile.route.cells};
   $("mind-route").textContent="Navigation: "+profile.route.status+(profile.route.cells.length?" · "+(profile.route.cells.length-1)+" remaining step(s)":"");
   paintMap(state.world,performance.now());
  }
  mindList("mind-relations",profile.relations.map(x=>entityName(state.world,x.id)+" · affinity "+(x.score>0?"+":"")+x.score+" · "+x.count+" contact(s)"),"No recorded personal contacts");
  mindList("mind-memory",profile.memory.slice().reverse().map(x=>mindTime(x.stamp)+" · "+x.kind+(x.other?" with "+entityName(state.world,x.other):"")+" · event "+x.event),"No recorded memories");
 }).catch(()=>{if(mindRequest===key){mindRequest="";$("mind-status").textContent="Mind changed; select the entity again or advance the clock to refresh."}});
}
function detail(){
 const e=state?.world?.entities.find(e=>e.id===selected);$("detail").textContent=e?JSON.stringify(e,null,2):"Select an entity.";
 $("entity-activity").hidden=!e;renderMind(e);
 if(!e)return;
 const recent=state.world.events.filter(event=>event.actor===e.id||event.target===e.id).slice(-6).reverse();
 const activities=new Map((state.world.activities||[]).map(a=>[a.id,a]));
 const items=recent.map(event=>{const a=activities.get(event.id),item=node("li",clockText(event)+" · "+(a?.detail||event.label));if(a){for(const line of a.dialogue)item.append(node("p",line.label+" #"+line.speaker+": "+line.text));const contact=contactText(a);if(contact)item.append(node("p",contact,"map-note"))}return item});
 if(!items.length)items.push(node("li","No matching event in the recent chronicle."));
 $("entity-activity-list").replaceChildren(...items);
}
function action(fn,clear=true){const work=queue.then(async()=>{try{if(clear)notice("");await fn()}catch(e){notice(e.message)}});queue=work;return work}
function bind(id,fn){$(id).addEventListener("click",()=>action(fn))}
function plannerControls(){
 const backend=$("backend").value,native=backend==="native",ai=backend==="ollama"||backend==="auto";
 $("native-tools").hidden=!native;$("model-field").hidden=!ai;$("model-note").hidden=!ai;$("model-architect").hidden=!ai;
}
$("backend").addEventListener("change",plannerControls);plannerControls();
bind("load-starter",()=>{$("prompt").value=$("starter").value;});
bind("generate",async()=>render(await api("generate",{prompt:$("prompt").value,backend:$("backend").value,model:$("model").value,seed:seed(),clock:$("clock-mode").value})));
bind("requirements",async()=>{$("architect-status").textContent="Extracting locally…";$("architect-details").hidden=true;render(await api("requirements",{prompt:$("prompt").value,model:$("model").value,seed:seed()}))});
bind("architect",async()=>{const contract=JSON.parse($("contract").value);$("architect-status").textContent="Compiling and verifying locally…";$("architect-details").hidden=true;render(await api("architect",{prompt:$("prompt").value,contract,model:$("model").value,seed:seed()}))});
bind("navigation",async()=>{
 const r=await api("navigation",{pack:pack(),seed:seed(),hours:2});$("pack").value=JSON.stringify(r.pack,null,2);editPack();
 refreshClockEditor();invalidateContractEvidence();$("lab-summary").hidden=true;$("result").textContent="Intelligent Navigation enabled. Review blocked cells and roads, validate and trial before creating.";
});
bind("autonomous-minds",async()=>{
 const r=await api("autonomous_minds",{pack:pack(),hours:2});$("pack").value=JSON.stringify(r.pack,null,2);editPack();
 refreshClockEditor();invalidateContractEvidence();$("lab-summary").hidden=true;$("result").textContent="Autonomous Minds enabled. Review controlled types, validate and trial before creating a new world.";
});
bind("living-agents",async()=>{
 const r=await api("living_agents",{pack:pack(),hours:2});$("pack").value=JSON.stringify(r.pack,null,2);editPack();
 refreshClockEditor();invalidateContractEvidence();$("lab-summary").hidden=true;$("result").textContent="Living Agents enabled. Review the activity tags and hourly schedules, then validate and trial before creating.";
});
bind("living-clock",async()=>{
 const r=await api("living_clock",{pack:pack(),hours:2});$("pack").value=JSON.stringify(r.pack,null,2);editPack();
 refreshClockEditor();invalidateContractEvidence();$("lab-summary").hidden=true;$("result").textContent="Living clock enabled. Review the new hourly movement schedules and rerun validation/trials before creating.";
});
bind("validate",async()=>{await api("validate",{pack:pack()});$("lab-summary").hidden=true;$("result").textContent="Validated"});
bind("visual",async()=>{await api("validate",{pack:pack()});editPack()});
bind("trial",async()=>render(await api("trial",{pack:pack(),seed:seed(),days:10})));
bind("balance",async()=>render(await api("balance",{pack:pack(),seed:seed(),days:10,rule:$("balance-rule").value,type:$("balance-type").value,target:Number($("balance-target").value)})));
bind("lab",async()=>render(await api("lab",{pack:pack(),seed:seed(),seeds:Number($("lab-seeds").value),days:Number($("lab-days").value)})));
bind("create",async()=>render(await api("create",{pack:pack(),seed:seed()})));
bind("step",async()=>render(await api("step",{revision:state.revision,days:1})));
bind("step-hour",async()=>render(await api("step_hour",{revision:state.revision})));
$("clock-speed").addEventListener("change",()=>{const value=Number($("clock-speed").value);action(async()=>render(await api("speed",{revision:state.revision,value})))});

for(const id of ["run","pause"])bind(id,async()=>render(await api("run",{revision:state.revision,enabled:id==="run"})));
$("filter").addEventListener("change",renderEntities);
$("map-theme").replaceChildren(...Object.entries(terrainThemes).map(([id,style])=>new Option(style.label,id)));
$("map-theme").addEventListener("change",()=>{if(state?.world)drawMap(state.world)});
const motionPreference=matchMedia("(prefers-reduced-motion: reduce)");
let motionOverride=false;
function applyMotionPreference(){
 if(!motionOverride)$("map-motion").value=motionPreference.matches?"instant":"smooth";
 if(!motionEnabled()){mapMotion.clear();mapCues=[]}
 if(state?.world)drawMap(state.world);
}
$("map-motion").addEventListener("change",()=>{motionOverride=true;applyMotionPreference()});
motionPreference.addEventListener("change",applyMotionPreference);applyMotionPreference();
document.addEventListener("visibilitychange",()=>{if(document.hidden){stopMapFrame();mapCues=[]}else if(state?.world)drawMap(state.world)});
$("map-view").addEventListener("change",()=>{const grid=$("map-view").value==="grid";$("map-zoom").disabled=grid;$("map-focus").disabled=grid;$("map-theme").disabled=grid;$("map-motion").disabled=grid;if(state?.world)drawMap(state.world)});
$("map-zoom").addEventListener("change",()=>{if($("map-zoom").value==="1")mapFocus=null;if(state?.world)drawMap(state.world)});
$("map-focus").addEventListener("click",()=>{const e=state?.world?.entities.find(x=>x.id===selected);if(!e){notice("Select an entity first.");return}mapFocus={x:e.x+.5,y:e.y+.5};$("map-view").value="iso";$("map-zoom").value="3";drawMap(state.world)});
$("pack").addEventListener("input",()=>{$("editor").replaceChildren();refreshClockEditor()});refreshClockEditor();
async function poll(){await action(async()=>render(await api("state")),false);setTimeout(poll,1000)}poll();
