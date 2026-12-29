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
function visualHash(x,y,salt=0){return Math.imul(x+73,73856093)^Math.imul(y+97,19349663)^Math.imul(salt+19,83492791)}
function poly(ctx,points,fill,stroke){ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fillStyle=fill;ctx.fill();if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=.7;ctx.stroke()}}
function ellipse(ctx,x,y,rx,ry,color){ctx.beginPath();ctx.ellipse(x,y,Math.max(.1,rx),Math.max(.1,ry),0,0,Math.PI*2);ctx.fillStyle=color;ctx.fill()}
function countBadge(ctx,x,y,count,s){
 const text="×"+count;ctx.font="bold "+Math.max(10,Math.min(17,s*.75))+"px sans-serif";
 const width=ctx.measureText(text).width+8,height=Math.max(14,Math.min(21,s*.95));
 ctx.fillStyle="#24382f";ctx.fillRect(x-width/2,y-height/2,width,height);
 ctx.fillStyle="#fff4d4";ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillText(text,x,y);
 ctx.textAlign="start";ctx.textBaseline="alphabetic";
}
function isoMap(ctx,w,zoom,focus){
 const {width:W,height:H}=ctx.canvas,nx=w.spec.width,ny=w.spec.height;
 const scale=Math.min((W-56)/(nx+ny),(H-106)/((nx+ny)*.51))*zoom,tw=2*scale,th=scale*1.02;
 const cx=focus?.x??nx/2,cy=focus?.y??ny/2;
 const p=(x,y)=>[W/2+(x-y-cx+cy)*scale,H/2+(x+y-cx-cy)*th/2+22];
 const grad=ctx.createLinearGradient(0,0,0,H);grad.addColorStop(0,"#344a3b");grad.addColorStop(1,"#12241f");ctx.fillStyle=grad;ctx.fillRect(0,0,W,H);
 const ground=["#849f50","#809f4e","#88a553","#7e9a4e","#90aa58","#829e50"];
 const path=["#c5a372","#bfa06c","#c9a771","#c2a16e"];
 const occupied=new Map();for(const e of w.entities){const k=e.x+","+e.y;if(!occupied.has(k))occupied.set(k,[]);occupied.get(k).push(e)}
 const sprites=[];
 for(let x=0;x<nx;x++)for(let y=0;y<ny;y++){
  const [sx,sy]=p(x+.5,y+.5);if(sx<-tw||sx>W+tw||sy<-th||sy>H+th)continue;
  const h=visualHash(x,y)>>>0,onPath=(Math.abs(x-nx*.46)<1.4||Math.abs(y-ny*.49)<1.15);
  const diamond=[[sx,sy-th/2],[sx+scale,sy],[sx,sy+th/2],[sx-scale,sy]];
  if(x===nx-1)poly(ctx,[[sx+scale,sy],[sx,sy+th/2],[sx,sy+th/2+scale*.65],[sx+scale,sy+scale*.65]],"#5b5334");
  if(y===ny-1)poly(ctx,[[sx-scale,sy],[sx,sy+th/2],[sx,sy+th/2+scale*.65],[sx-scale,sy+scale*.65]],"#443c29");
  poly(ctx,diamond,onPath?path[h%path.length]:ground[h%ground.length]);
  if(!onPath&&scale>=5&&h%3===0){
   for(let i=0;i<3;i++){const a=((visualHash(x,y,i)>>>0)%11-5)*scale*.09,yy=sy+(i-1)*scale*.11;
    ctx.strokeStyle=i%2?"#93b05c":"#b3c77c";ctx.lineWidth=Math.max(.55,scale*.022);ctx.beginPath();ctx.moveTo(sx+a,yy+scale*.12);ctx.lineTo(sx+a-scale*.07,yy-scale*.11);ctx.moveTo(sx+a,yy+scale*.12);ctx.lineTo(sx+a+scale*.12,yy-scale*.05);ctx.stroke()}
   if(h%13===0)ellipse(ctx,sx,sy,scale*.06,scale*.04,"#e8d898");
  }else if(onPath&&h%3===0){ellipse(ctx,sx+scale*.17,sy-scale*.1,scale*.045,scale*.025,"#a58c61");ellipse(ctx,sx-scale*.25,sy+scale*.11,scale*.052,scale*.028,"#d9bb85")}
  if(!onPath&&!occupied.has(x+","+y)&&h%17===0&&scale>=4)sprites.push({x:x+.5,y:y+.5,tree:true,id:h});
 }
 // Co-located groups are represented by an exact count, not fictitious positions.
 for(const items of occupied.values()){
  const groups=new Map();for(const e of items){if(!groups.has(e.type))groups.set(e.type,[]);groups.get(e.type).push(e)}
  const visible=[];for(const group of groups.values()){
   group.sort((a,b)=>a.id-b.id);
   if(group.length>3)visible.push({...(group.find(e=>e.id===selected)||group[0]),stackCount:group.length});else visible.push(...group);
  }
  visible.forEach((e,i)=>{const ring=Math.min(.32,.12*Math.sqrt(i));const a=i*2.399963; sprites.push({...e,x:e.x+.5+Math.cos(a)*ring,y:e.y+.5+Math.sin(a)*ring})});
 }
 sprites.sort((a,b)=>(a.x+a.y)-(b.x+b.y)||a.x-b.x||a.id-b.id);
 const badges=[],s=Math.max(3,scale),roof=["#965048","#397e88","#c29951","#68568a","#507a52"];
 for(const e of sprites){
  const [sx,sy]=p(e.x,e.y);if(sx<-s*3||sx>W+s*3||sy<-s*3||sy>H+s*3)continue;
  ellipse(ctx,sx,sy+s*.07,s*.43,s*.19,"#2c3c2c55");
  if(e.tree){
   poly(ctx,[[sx-s*.08,sy],[sx+s*.08,sy],[sx+s*.045,sy-s*.84],[sx-s*.05,sy-s*.84]],"#77583a");
   for(const [dx,dy,r,c] of [[0,-.9,.50,"#456c3c"],[-.34,-.96,.35,"#5b823f"],[.36,-.94,.36,"#527b3d"],[.08,-1.27,.42,"#719449"],[-.18,-1.39,.34,"#87a852"],[.29,-1.25,.31,"#91af59"],[-.35,-1.12,.17,"#a4be69"],[.03,-1.57,.18,"#aec574"]])ellipse(ctx,sx+dx*s,sy+dy*s,r*s,r*s*.82,c);
   if((e.id>>>0)%5===0)for(let i=0;i<5;i++){const a=i*2.4;ellipse(ctx,sx+Math.cos(a)*s*.31,sy-s*1.1+Math.sin(a)*s*.24,s*.055,s*.042,"#edf0c4")}
   continue
  }
  const color=palette[w.spec.types.findIndex(t=>t.id===e.type)%palette.length],id=e.type;
  if(e.stackCount)badges.push([sx,sy+s*.2,e.stackCount]);
  if(e.id===selected){ellipse(ctx,sx,sy+s*.1,s*.56,s*.24,"#f2e396");ellipse(ctx,sx,sy+s*.1,s*.43,s*.15,"#557247")}
  if(/(^|_)(market|stall|shop)(_|$)/.test(id)){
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
  }else if(/(^|_)(shelter|house|depot|workshop|building)(_|$)/.test(id)){
   const c=roof[(visualHash(e.id,0)>>>0)%roof.length],a=s*.63,b=s*.30,h=s*.76;
   poly(ctx,[[sx-a,sy-b],[sx,sy],[sx,sy-h],[sx-a,sy-b-h]],"#977452");
   poly(ctx,[[sx,sy],[sx+a,sy-b],[sx+a,sy-b-h],[sx,sy-h]],"#705239");
   poly(ctx,[[sx-a*1.13,sy-b-h],[sx,sy-h+s*.05],[sx+a*1.13,sy-b-h],[sx,sy-b*2-h-s*.34]],c);
   poly(ctx,[[sx-a*1.13,sy-b-h],[sx,sy-h+s*.05],[sx,sy-h+s*.18],[sx-a*1.13,sy-b-h+s*.14]],"#cdb88b");
   for(let i=0;i<3;i++)ellipse(ctx,sx+(i-1)*s*.22,sy-s*.16,s*.095,s*.075,["#e0b952","#8ab05c","#cb7252"][i]);
  }else if(/(^|_)(field|crop|garden|farm)(_|$)/.test(id)){
   poly(ctx,[[sx,sy-s*.32],[sx+s*.7,sy],[sx,sy+s*.32],[sx-s*.7,sy]],"#735238");
   for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){const xx=sx+(i-j)*s*.19,yy=sy+(i+j)*s*.10;ellipse(ctx,xx,yy-s*.08,s*.09,s*.16,"#bdd368")}
  }else if(/(^|_)(farmer|survivor|infected|zombie|horde|merchant|trader|citizen|villager|weaver|courier|worker|human|person|npc|guard|resident)(_|$)/.test(id)){
   const shade=(visualHash(e.id,2)>>>0)%3,skin=["#e5bd88","#c89463","#ad7951"][shade];
   ctx.lineCap="round";ctx.lineWidth=Math.max(1,s*.11);ctx.strokeStyle="#403c32";ctx.beginPath();ctx.moveTo(sx-s*.10,sy-s*.04);ctx.lineTo(sx-s*.13,sy-s*.28);ctx.moveTo(sx+s*.10,sy-s*.04);ctx.lineTo(sx+s*.10,sy-s*.28);ctx.stroke();
   ellipse(ctx,sx-s*.13,sy-s*.015,s*.105,s*.05,"#544333");ellipse(ctx,sx+s*.13,sy-s*.015,s*.105,s*.05,"#544333");
   ctx.strokeStyle=skin;ctx.lineWidth=Math.max(1,s*.10);ctx.beginPath();ctx.moveTo(sx-s*.18,sy-s*.54);ctx.lineTo(sx-s*.26,sy-s*.33);ctx.moveTo(sx+s*.18,sy-s*.54);ctx.lineTo(sx+s*.25,sy-s*.33);ctx.stroke();
   poly(ctx,[[sx-s*.18,sy-s*.62],[sx+s*.18,sy-s*.62],[sx+s*.22,sy-s*.25],[sx-s*.22,sy-s*.25]],color,"#38463b");
   poly(ctx,[[sx+s*.06,sy-s*.62],[sx+s*.18,sy-s*.62],[sx+s*.22,sy-s*.25],[sx+s*.08,sy-s*.25]],"#283a3640");
   poly(ctx,[[sx-s*.20,sy-s*.36],[sx+s*.20,sy-s*.36],[sx+s*.21,sy-s*.31],[sx-s*.21,sy-s*.31]],"#705037");
   ellipse(ctx,sx,sy-s*.76,s*.17,s*.19,skin);ellipse(ctx,sx,sy-s*.86,s*.18,s*.085,["#6a4530","#a46c42","#4c4031"][shade]);
   if(shade===1){ellipse(ctx,sx,sy-s*.87,s*.25,s*.075,"#dcbb73");ellipse(ctx,sx,sy-s*.92,s*.15,s*.085,"#b99055")}
  }else{
   // Arbitrary generated types remain generic colored markers instead of invented characters.
   poly(ctx,[[sx,sy-s*.86],[sx+s*.27,sy-s*.44],[sx,sy-s*.06],[sx-s*.27,sy-s*.44]],color,"#344b3e");
   poly(ctx,[[sx,sy-s*.86],[sx,sy-s*.06],[sx-s*.27,sy-s*.44]],"#ffffff38");
  }
 }
 for(const [x,y,count] of badges)countBadge(ctx,x,y,count,s);
}
function drawMap(w){
 const canvas=$("map"),ctx=canvas.getContext("2d"),width=canvas.width,height=canvas.height;
 ctx.clearRect(0,0,width,height);
 if($("map-view").value==="iso"){isoMap(ctx,w,Number($("map-zoom").value),mapFocus);return}
 const dx=width/w.spec.width,dy=height/w.spec.height;
 ctx.fillStyle="#0b1713";ctx.fillRect(0,0,width,height);ctx.strokeStyle="#263b31";ctx.lineWidth=1;
 for(let x=0;x<=w.spec.width;x++){ctx.beginPath();ctx.moveTo(x*dx,0);ctx.lineTo(x*dx,height);ctx.stroke()}
 for(let y=0;y<=w.spec.height;y++){ctx.beginPath();ctx.moveTo(0,y*dy);ctx.lineTo(width,y*dy);ctx.stroke()}
 const counts=new Map();
 for(const e of w.entities){const color=palette[w.spec.types.findIndex(t=>t.id===e.type)%palette.length];ellipse(ctx,(e.x+.5)*dx,(e.y+.5)*dy,Math.max(2,Math.min(dx,dy)*.27),Math.max(2,Math.min(dx,dy)*.27),color);const key=e.x+","+e.y;counts.set(key,(counts.get(key)||0)+1)}
 if(Math.min(dx,dy)>=12)for(const [key,count] of counts)if(count>3){const [x,y]=key.split(",").map(Number);countBadge(ctx,(x+.5)*dx,(y+.5)*dy,count,Math.min(dx,dy)*.55)}
}

function render(s){state=s;$("connection").textContent="Connected";$("author").hidden=!!s.world;$("dashboard").hidden=!s.world;
 if(s.job){const signature=JSON.stringify(s.job);
 if(signature!==lastJob){lastJob=signature;$("lab-summary").hidden=true;if(s.job.status==="pending")$("result").textContent="Working locally…";else if(s.job.status==="error"){if(["requirements","architect"].includes(s.job.op))$("architect-status").textContent=s.job.error;else $("result").textContent=s.job.error;}
 else {const r=s.job.result;if(["requirements","architect"].includes(s.job.op)){renderArchitect(s.job.op,r);$("result").textContent=""}else if(s.job.op==="lab"){renderLab(r);$("result").textContent="Multi-seed lab completed."}else {if(r.pack){$("pack").value=JSON.stringify(r.pack,null,2);$("editor").replaceChildren()}$("result").textContent=JSON.stringify(r.pack?{...r,pack:"Pack available above"}:r,null,2)}}}}
 if(!s.world)return;const w=s.world;
 $("title").textContent=w.summary.name;$("day").textContent="Day "+w.summary.day+(s.running?" · Running":" · Paused");
 if(displayedRevision===s.revision)return;displayedRevision=s.revision;
 const metrics=$("metrics");metrics.replaceChildren();for(const t of w.spec.types){const m=node("div",undefined,"metric");m.append(node("strong",w.summary.counts[t.id]||0),node("span",t.label));metrics.append(m)}
 const types=JSON.stringify(w.spec.types.map(x=>[x.id,x.label]));if(types!==filterTypes){filterTypes=types;$("filter").replaceChildren(new Option("All types",""),...w.spec.types.map(t=>new Option(t.label,t.id)))}
 const exported=JSON.stringify(w.spec,null,2);if($("export").value!==exported)$("export").value=exported;
 drawMap(w);
 const mobile=new Set(w.spec.rules.flatMap(r=>r.effects.filter(e=>["approach","wander","disperse"].includes(e.op)).map(e=>r[e.side])));
 const populations=new Map(),cells=new Map(),peak=new Map();
 for(const e of w.entities)if(mobile.has(e.type)){populations.set(e.type,(populations.get(e.type)||0)+1);const key=e.type+","+e.x+","+e.y;const count=(cells.get(key)||0)+1;cells.set(key,count);peak.set(e.type,Math.max(peak.get(e.type)||0,count))}
 const crowded=[...peak].filter(([type,count])=>count>=4&&count*2>=populations.get(type));
 $("map-crowding").hidden=!crowded.length;
 $("map-crowding").textContent=crowded.length?"Current gathering: "+crowded.map(([type,count])=>count+" "+type+" on one tile").join("; ")+". Review if unintended.":"";
 $("legend").replaceChildren(...w.spec.types.map((t,i)=>node("span","● "+t.label,"legend-"+i)));
 $("events").replaceChildren(...w.events.slice().reverse().map(e=>node("p","Day "+e.day+" · "+e.label+" · #"+e.actor+(e.target?" → #"+e.target:"")+" · event "+e.id+(e.parents.length?" ← "+e.parents.join(", "):""),"rule")));
 $("rules").replaceChildren(...w.spec.rules.map(r=>node("div",r.label+" · "+r.actor+(r.target?" → "+r.target:"")+" · priority "+r.priority,"rule")));
 renderEntities();if(s.error)notice(s.error);
}
function renderEntities(){if(!state?.world)return;const w=state.world,root=$("entities"),prior=document.activeElement?.dataset?.entity;root.replaceChildren();
 for(const e of w.entities.filter(e=>!$("filter").value||e.type===$("filter").value)){const b=node("button","#"+e.id+" "+e.type+" · ("+e.x+", "+e.y+")","record");b.dataset.entity=e.id;b.onclick=()=>{selected=e.id;detail();drawMap(w)};root.append(b);if(String(e.id)===prior)b.focus({preventScroll:true})}detail()}
function detail(){
 const e=state?.world?.entities.find(e=>e.id===selected);$("detail").textContent=e?JSON.stringify(e,null,2):"Select an entity.";
 $("entity-activity").hidden=!e;
 if(!e)return;
 const recent=state.world.events.filter(event=>event.actor===e.id||event.target===e.id).slice(-6).reverse();
 const items=recent.map(event=>node("li","Day "+event.day+" · "+event.label));
 if(!items.length)items.push(node("li","No matching event in the recent chronicle."));
 $("entity-activity-list").replaceChildren(...items);
}
function action(fn,clear=true){const work=queue.then(async()=>{try{if(clear)notice("");await fn()}catch(e){notice(e.message)}});queue=work;return work}
function bind(id,fn){$(id).addEventListener("click",()=>action(fn))}
bind("generate",async()=>render(await api("generate",{prompt:$("prompt").value,backend:$("backend").value,model:$("model").value,seed:seed()})));
bind("requirements",async()=>{$("architect-status").textContent="Extracting locally…";$("architect-details").hidden=true;render(await api("requirements",{prompt:$("prompt").value,model:$("model").value,seed:seed()}))});
bind("architect",async()=>{const contract=JSON.parse($("contract").value);$("architect-status").textContent="Compiling and verifying locally…";$("architect-details").hidden=true;render(await api("architect",{prompt:$("prompt").value,contract,model:$("model").value,seed:seed()}))});
bind("validate",async()=>{await api("validate",{pack:pack()});$("lab-summary").hidden=true;$("result").textContent="Validated"});
bind("visual",async()=>{await api("validate",{pack:pack()});editPack()});
bind("trial",async()=>render(await api("trial",{pack:pack(),seed:seed(),days:10})));
bind("balance",async()=>render(await api("balance",{pack:pack(),seed:seed(),days:10,rule:$("balance-rule").value,type:$("balance-type").value,target:Number($("balance-target").value)})));
bind("lab",async()=>render(await api("lab",{pack:pack(),seed:seed(),seeds:Number($("lab-seeds").value),days:Number($("lab-days").value)})));
bind("create",async()=>render(await api("create",{pack:pack(),seed:seed()})));
bind("step",async()=>render(await api("step",{revision:state.revision,days:1})));
for(const id of ["run","pause"])bind(id,async()=>render(await api("run",{revision:state.revision,enabled:id==="run"})));
$("filter").addEventListener("change",renderEntities);
$("map-view").addEventListener("change",()=>{$("map-zoom").disabled=$("map-view").value==="grid";$("map-focus").disabled=$("map-view").value==="grid";if(state?.world)drawMap(state.world)});
$("map-zoom").addEventListener("change",()=>{if($("map-zoom").value==="1")mapFocus=null;if(state?.world)drawMap(state.world)});
$("map-focus").addEventListener("click",()=>{const e=state?.world?.entities.find(x=>x.id===selected);if(!e){notice("Select an entity first.");return}mapFocus={x:e.x+.5,y:e.y+.5};$("map-view").value="iso";$("map-zoom").value="3";drawMap(state.world)});
$("pack").addEventListener("input",()=>$("editor").replaceChildren());
async function poll(){await action(async()=>render(await api("state")),false);setTimeout(poll,1000)}poll();
