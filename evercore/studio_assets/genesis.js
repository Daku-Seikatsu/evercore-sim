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
function drawCharacter(ctx,sx,sy,s,e,role,color){
 // Oversized readable silhouettes anchored at the real entity cell.
 const shade=(visualHash(e.id,2)>>>0)%3,skin=["#e6bd92","#bd865d","#8e6048"][shade],hair=["#493628","#734a37","#302c30"][shade];
 let face=skin,shirt=color,pants="#46514c",boots="#473b32";
 const zombie=role==="zombie"||role==="horde",infected=role==="infected",horde=role==="horde";
 if(zombie){face=horde?"#80936e":"#9cb48b";shirt=horde?"#433d54":["#65785e","#6e6c55","#75816c"][shade];pants="#4b5551";boots="#343a35"}
 if(infected){face="#c2bc91";shirt="#bd9259";pants="#615d50"}
 if(role==="survivor"){shirt=["#43776d","#667b49","#5b7382"][shade];pants="#605744"}
 if(role==="guard"){shirt="#6a7585";pants="#394751"}
 if(role==="medic"){shirt="#e7e6d8";pants="#53717b"}
 if(role==="farmer"){shirt="#d3a55d";pants="#627346"}
 if(role==="merchant"){shirt=["#ac6a52","#9471ad","#417d88"][shade];pants="#5f463b"}
 if(role==="worker"){shirt="#577c8b";pants="#535c59"}
 if(role==="mage"){shirt=["#785aa0","#437d91","#ad7850"][shade];pants="#473f59"}
 if(role==="mobile"){face="#c3cad1";shirt=color;pants="#3b4b55"}
 const h=horde?1.20:1, x=(v)=>sx+v*s*h,y=(v)=>sy+v*s*h;
 const line=(pts,c,w)=>strokeLine(ctx,pts.map(([a,b])=>[x(a),y(b)]),c,w*s*h);
 const oval=(a,b,rx,ry,c)=>ellipse(ctx,x(a),y(b),rx*s*h,ry*s*h,c);
 const shape=(pts,c,edge)=>poly(ctx,pts.map(([a,b])=>[x(a),y(b)]),c,edge);
 if(role==="robot"){
  line([[-.22,-.05],[-.24,-.42]],"#34474d",.19);line([[.22,-.05],[.24,-.42]],"#34474d",.19);
  oval(-.22,-.025,.17,.07,"#23383d");oval(.22,-.025,.17,.07,"#23383d");
  shape([[-.36,-.93],[.36,-.93],[.30,-.35],[-.30,-.35]],"#758994","#263b43");
  shape([[-.25,-.82],[.25,-.82],[.25,-.5],[-.25,-.5]],"#374d58");oval(0,-.65,.08,.095,color);
  line([[-.37,-.85],[-.49,-.48]],"#819ca3",.12);line([[.37,-.85],[.49,-.48]],"#819ca3",.12);
  shape([[-.31,-1.42],[.31,-1.42],[.35,-1.04],[-.35,-1.04]],"#a5b8bf","#2e4650");
  shape([[-.23,-1.31],[.23,-1.31],[.23,-1.14],[-.23,-1.14]],"#243b45");
  oval(-.11,-1.22,.065,.045,"#7ff4fc");oval(.11,-1.22,.065,.045,"#7ff4fc");
  line([[.05,-1.42],[.12,-1.61]],"#607980",.055);oval(.12,-1.61,.055,.055,"#7ff4fc");return
 }
 // Legs and boots: undead limp rather than standing like healthy civilians.
 line([[-.15,-.33],[-.21,-.035]],pants,.18);
 line([[.16,-.33],[zombie?.29:.18,-.045]],pants,.18);
 oval(-.20,-.018,.14,.07,boots);oval(zombie?.30:.19,-.018,.14,.07,boots);
 if(role==="survivor"){shape([[-.39,-.91],[-.05,-1.02],[.05,-.43],[-.39,-.42]],"#806d49","#3e473c");line([[-.26,-.81],[-.27,-.47]],"#b2a075",.06)}
 // Arms: visibly extended for zombies, neutral or carrying for people.
 if(zombie){line([[-.30,-.88],[-.48,-.74],[-.61,-.72]],face,.14);line([[.30,-.86],[.50,-.76],[.68,-.79]],face,.14);oval(-.63,-.71,.075,.065,face);oval(.69,-.79,.075,.065,face)}
 else{line([[-.28,-.9],[-.37,-.61],[-.28,-.48]],face,.125);line([[.29,-.9],[.38,-.65],[.33,-.48]],face,.125)}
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
  if(role==="guard"){oval(0,-1.37,.31,.13,"#87939a");shape([[-.28,-1.38],[.28,-1.38],[.23,-1.25],[-.23,-1.25]],"#647583");shape([[.25,-.87],[.53,-.84],[.51,-.48],[.38,-.38],[.23,-.5]],"#8b9ba7","#41545d");line([[.37,-.77],[.37,-.50]],"#d3dfe1",.045)}
  if(role==="medic"){shape([[.19,-.60],[.52,-.60],[.52,-.31],[.19,-.31]],"#e9e3ce","#5e696a");line([[.34,-.55],[.34,-.36]],"#ae665d",.05);line([[.25,-.455],[.43,-.455]],"#ae665d",.05)}
  if(role==="merchant"){shape([[-.21,-.75],[.21,-.75],[.25,-.34],[-.25,-.34]],"#d5c1a1");shape([[.2,-.57],[.51,-.57],[.51,-.33],[.2,-.33]],"#a17948","#685335");oval(.35,-.59,.12,.06,"#b6c878")}
  if(role==="worker"){oval(0,-1.36,.31,.08,"#d1a04d");oval(0,-1.44,.21,.11,"#e7bd65");shape([[.20,-.65],[.50,-.65],[.50,-.33],[.20,-.33]],"#98744b","#594932")}
  if(role==="mage"){shape([[-.39,-1.31],[.39,-1.31],[.16,-1.48],[.04,-1.77],[-.22,-1.48]],shirt,"#47384f");line([[.48,-.04],[.48,-1.24]],"#987149",.06);oval(.48,-1.27,.095,.11,"#9fd4d5")}
  if(role==="survivor"){line([[-.21,-.96],[.17,-.44]],"#c5b28b",.07);oval(.25,-.55,.08,.10,"#d2bc80")}
  if(role==="mobile"){shape([[-.12,-.83],[.12,-.83],[0,-.60]],"#d9e1df")}
 }
}
function drawAnimal(ctx,x,y,s,e,color){
 const fur=["#9e7954","#bba37a","#69776e"][(visualHash(e.id,4)>>>0)%3];
 for(const dx of [-.33,-.06,.22,.42])strokeLine(ctx,[[x+dx*s,y-s*.43],[x+dx*s,y]],"#594e42",s*.10);
 ellipse(ctx,x,y-s*.50,s*.48,s*.27,fur);ellipse(ctx,x+s*.43,y-s*.73,s*.23,s*.24,fur);
 poly(ctx,[[x+s*.29,y-s*.87],[x+s*.34,y-s*1.12],[x+s*.47,y-s*.87]],fur,"#594e42");
 ellipse(ctx,x+s*.52,y-s*.75,s*.035,s*.035,"#332d27");strokeLine(ctx,[[x-s*.40,y-s*.62],[x-s*.66,y-s*.78]],fur,s*.11);
 ellipse(ctx,x+s*.04,y-s*.53,s*.14,s*.11,color);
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
function isoMap(ctx,w,zoom,focus){
 const {width:W,height:H}=ctx.canvas,nx=w.spec.width,ny=w.spec.height;
 const scale=Math.min((W-56)/(nx+ny),(H-106)/((nx+ny)*.51))*zoom,tw=2*scale,th=scale*1.02;
 const cx=focus?.x??nx/2,cy=focus?.y??ny/2;
 const p=(x,y)=>[W/2+(x-y-cx+cy)*scale,H/2+(x+y-cx-cy)*th/2+22];
 const grad=ctx.createLinearGradient(0,0,0,H);grad.addColorStop(0,"#344a3b");grad.addColorStop(1,"#12241f");ctx.fillStyle=grad;ctx.fillRect(0,0,W,H);
 const ground=["#849f50","#809f4e","#88a553","#7e9a4e","#90aa58","#829e50"];
 const path=["#c5a372","#bfa06c","#c9a771","#c2a16e"];
 const occupied=new Map();for(const e of w.entities){const k=e.x+","+e.y;if(!occupied.has(k))occupied.set(k,[]);occupied.get(k).push(e)}
 const sprites=[],mobile=movementTypes(w.spec),appearances=new Map(w.spec.types.map(t=>[t.id,appearanceFor(t,mobile.has(t.id))]));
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
  const color=palette[w.spec.types.findIndex(t=>t.id===e.type)%palette.length],role=appearances.get(e.type)||"unknown";
  if(e.stackCount)badges.push([sx,sy+s*.2,e.stackCount]);
  if(e.id===selected){ellipse(ctx,sx,sy+s*.1,s*.56,s*.24,"#f2e396");ellipse(ctx,sx,sy+s*.1,s*.43,s*.15,"#557247")}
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
   drawCharacter(ctx,sx,sy,s,e,role,color);
  }else if(role==="animal"){
   drawAnimal(ctx,sx,sy,s,e,color);
  }else{
   drawObject(ctx,sx,sy,s,role,color);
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
 else {const r=s.job.result;if(["requirements","architect"].includes(s.job.op)){renderArchitect(s.job.op,r);$("result").textContent=""}else if(s.job.op==="lab"){renderLab(r);$("result").textContent="Multi-seed lab completed."}else {if(r.pack){$("pack").value=JSON.stringify(r.pack,null,2);$("editor").replaceChildren();if(r.backend==="native"&&typeof r.source==="string")$("prompt").value=r.source}$("result").textContent=JSON.stringify(r.pack?{...r,source:undefined,pack:"Pack available above"}:r,null,2)}}}}
 if(!s.world)return;const w=s.world;
 $("title").textContent=w.summary.name;$("day").textContent="Day "+w.summary.day+(s.running?" · Running":" · Paused");
 if(displayedRevision===s.revision)return;displayedRevision=s.revision;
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
 $("events").replaceChildren(...w.events.slice().reverse().map(e=>node("p","Day "+e.day+" · "+e.label+" · #"+e.actor+(e.target?" → #"+e.target:"")+" · event "+e.id+(e.parents.length?" ← "+e.parents.join(", "):""),"rule")));
 $("rules").replaceChildren(...w.spec.rules.map(r=>node("div",r.label+" · "+r.actor+(r.target?" → "+r.target:"")+" · priority "+r.priority,"rule")));
 renderEntities();if(s.error)notice(s.error);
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
function plannerControls(){
 const backend=$("backend").value,native=backend==="native",ai=backend==="ollama"||backend==="auto";
 $("native-tools").hidden=!native;$("model-field").hidden=!ai;$("model-note").hidden=!ai;$("model-architect").hidden=!ai;
}
$("backend").addEventListener("change",plannerControls);plannerControls();
bind("load-starter",()=>{$("prompt").value=$("starter").value;});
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
