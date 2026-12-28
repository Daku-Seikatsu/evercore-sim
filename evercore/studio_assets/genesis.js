"use strict";
const $=id=>document.getElementById(id), token=document.querySelector('meta[name="studio-token"]').content;
let state=null,queue=Promise.resolve(),lastJob="",selected=0,displayedRevision=-1,filterTypes="";
const palette=["#91e3a2","#efb07b","#ed777e","#a9b5fc","#f0df82","#70d6dd","#d5a1ee","#c8d0d1","#ff95c0","#9cb2ff","#9ee3dc","#cddc65","#d6a885","#9fa7ad","#7bcd64","#f1b7ff"];
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
async function api(op,fields={}){const res=await fetch("/api",{method:"POST",headers:{"Content-Type":"application/json","X-Studio-Token":token},body:JSON.stringify({op,...fields})});if(!res.ok)throw Error("Request rejected. Check input or refresh the saved revision.");return res.json()}
const pack=()=>JSON.parse($("pack").value),seed=()=>Number($("seed").value);
function notice(text){$("error").textContent=text}
function editPack(){const p=pack(),root=$("editor");root.replaceChildren();
 function update(){ $("pack").value=JSON.stringify(p,null,2); editPack() }
 function actionButton(title,fn){const b=node("button",title);b.type="button";b.onclick=fn;return b}
 const top=node("div",undefined,"fields");for(const k of ["name","width","height","capacity"])field(top,k,p,k);root.append(top);
 function field(parent,title,obj,k){const label=node("label",title),input=node("input");input.value=obj[k];if(typeof obj[k]==="number")input.type="number";input.addEventListener("change",()=>{obj[k]=input.type==="number"?Number(input.value):input.value;$("pack").value=JSON.stringify(p,null,2)});label.append(input);parent.append(label)}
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
  ...s.type_population_alerts.map(x=>x.type+" — half initial population or less: "+list(x.half_population_seeds)+"; absent: "+list(x.zero_population_seeds)),
  ...r.stock_pressure.map(x=>x.attribute+" — all at floor: "+x.all_at_floor_seeds+", all at ceiling: "+x.all_at_ceiling_seeds+", split bounds: "+x.split_bounds_seeds+", no holders: "+x.no_holders_seeds+" (seed counts); net change range "+x.min_net_change+" to "+x.max_net_change)
 ].map(t=>node("li",t)));
 $("lab-report").textContent=JSON.stringify(r,null,2);
 $("lab-summary").hidden=false;
}
function render(s){state=s;$("connection").textContent="Connected";$("author").hidden=!!s.world;$("dashboard").hidden=!s.world;
 if(s.job){const signature=JSON.stringify(s.job);
 if(signature!==lastJob){lastJob=signature;$("lab-summary").hidden=true;if(s.job.status==="pending")$("result").textContent="Working locally…";else if(s.job.status==="error")$("result").textContent=s.job.error;
 else {const r=s.job.result;if(s.job.op==="lab"){renderLab(r);$("result").textContent="Multi-seed lab completed."}else {if(r.pack){$("pack").value=JSON.stringify(r.pack,null,2);$("editor").replaceChildren()}$("result").textContent=JSON.stringify(r.pack?{...r,pack:"Pack available above"}:r,null,2)}}}}
 if(!s.world)return;const w=s.world;
 $("title").textContent=w.summary.name;$("day").textContent="Day "+w.summary.day+(s.running?" · Running":" · Paused");
 if(displayedRevision===s.revision)return;displayedRevision=s.revision;
 const metrics=$("metrics");metrics.replaceChildren();for(const t of w.spec.types){const m=node("div",undefined,"metric");m.append(node("strong",w.summary.counts[t.id]||0),node("span",t.label));metrics.append(m)}
 const types=JSON.stringify(w.spec.types.map(x=>[x.id,x.label]));if(types!==filterTypes){filterTypes=types;$("filter").replaceChildren(new Option("All types",""),...w.spec.types.map(t=>new Option(t.label,t.id)))}
 const exported=JSON.stringify(w.spec,null,2);if($("export").value!==exported)$("export").value=exported;
 const ctx=$("map").getContext("2d"),width=$("map").width,height=$("map").height,dx=width/w.spec.width,dy=height/w.spec.height;ctx.clearRect(0,0,width,height);
 ctx.strokeStyle="#263b31";ctx.lineWidth=1;for(let x=0;x<=w.spec.width;x++){ctx.beginPath();ctx.moveTo(x*dx,0);ctx.lineTo(x*dx,height);ctx.stroke()}for(let y=0;y<=w.spec.height;y++){ctx.beginPath();ctx.moveTo(0,y*dy);ctx.lineTo(width,y*dy);ctx.stroke()}
 const color=t=>palette[w.spec.types.findIndex(x=>x.id===t)%palette.length];
 for(const e of w.entities){ctx.fillStyle=color(e.type);ctx.beginPath();ctx.arc((e.x+.5)*dx,(e.y+.5)*dy,Math.max(2,Math.min(dx,dy)*.27),0,Math.PI*2);ctx.fill()}
 $("legend").replaceChildren(...w.spec.types.map((t,i)=>node("span","● "+t.label,"legend-"+i)));
 $("events").replaceChildren(...w.events.slice().reverse().map(e=>node("p","Day "+e.day+" · "+e.label+" · #"+e.actor+(e.target?" → #"+e.target:"")+" · event "+e.id+(e.parents.length?" ← "+e.parents.join(", "):""),"rule")));
 $("rules").replaceChildren(...w.spec.rules.map(r=>node("div",r.label+" · "+r.actor+(r.target?" → "+r.target:"")+" · priority "+r.priority,"rule")));
 renderEntities();if(s.error)notice(s.error);
}
function renderEntities(){if(!state?.world)return;const w=state.world,root=$("entities"),prior=document.activeElement?.dataset?.entity;root.replaceChildren();
 for(const e of w.entities.filter(e=>!$("filter").value||e.type===$("filter").value)){const b=node("button","#"+e.id+" "+e.type+" · ("+e.x+", "+e.y+")","record");b.dataset.entity=e.id;b.onclick=()=>{selected=e.id;detail()};root.append(b);if(String(e.id)===prior)b.focus({preventScroll:true})}detail()}
function detail(){const e=state?.world?.entities.find(e=>e.id===selected);$("detail").textContent=e?JSON.stringify(e,null,2):"Select an entity."}
function action(fn,clear=true){const work=queue.then(async()=>{try{if(clear)notice("");await fn()}catch(e){notice(e.message)}});queue=work;return work}
function bind(id,fn){$(id).addEventListener("click",()=>action(fn))}
bind("generate",async()=>render(await api("generate",{prompt:$("prompt").value,backend:$("backend").value,model:$("model").value,seed:seed()})));
bind("validate",async()=>{await api("validate",{pack:pack()});$("lab-summary").hidden=true;$("result").textContent="Validated"});
bind("visual",async()=>{await api("validate",{pack:pack()});editPack()});
bind("trial",async()=>render(await api("trial",{pack:pack(),seed:seed(),days:10})));
bind("balance",async()=>render(await api("balance",{pack:pack(),seed:seed(),days:10,rule:$("balance-rule").value,type:$("balance-type").value,target:Number($("balance-target").value)})));
bind("lab",async()=>render(await api("lab",{pack:pack(),seed:seed(),seeds:Number($("lab-seeds").value),days:Number($("lab-days").value)})));
bind("create",async()=>render(await api("create",{pack:pack(),seed:seed()})));
bind("step",async()=>render(await api("step",{revision:state.revision,days:1})));
for(const id of ["run","pause"])bind(id,async()=>render(await api("run",{revision:state.revision,enabled:id==="run"})));
$("filter").addEventListener("change",renderEntities);
$("pack").addEventListener("input",()=>$("editor").replaceChildren());
async function poll(){await action(async()=>render(await api("state")),false);setTimeout(poll,1000)}poll();
