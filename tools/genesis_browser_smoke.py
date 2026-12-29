"""Live Chromium acceptance for Genesis generation, editor, and persistence."""
import argparse
import json
import re
from pathlib import Path
import tempfile
import threading
import time
from unittest.mock import patch
from evercore.genesis_planner import apocalypse, entity, attr, group, rule, effect
from evercore.genesis_studio import GenesisStudio
from evercore.studio import make_server

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--axe-script",type=Path);args=parser.parse_args()
    from playwright.sync_api import sync_playwright,expect
    violations=[]
    with tempfile.TemporaryDirectory() as d:
        studio=GenesisStudio(Path(d)/"genesis.db")
        with make_server(studio,0,genesis=True) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch()
                    page=browser.new_page(viewport={"width":1200,"height":900},bypass_csp=bool(args.axe_script))
                    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    def scan(label,target=page):
                        if not args.axe_script:return
                        target.add_script_tag(path=str(args.axe_script.resolve()))
                        report=target.evaluate("""async () => { const r=await axe.run(document,{runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa"]}}); return {passes:r.passes.length,incomplete:r.incomplete.map(x=>x.id),violations:r.violations.map(x=>({id:x.id,nodes:x.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))}; }""")
                        print(label,json.dumps(report),flush=True)
                        assert report["passes"],"Empty axe result"
                        violations.extend(report["violations"])
                    scan("Genesis creator desktop")
                    expect(page.locator("#backend")).to_have_value("native")
                    expect(page.locator("#clock-mode")).to_have_value("agents")
                    expect(page.locator("#model")).not_to_be_visible()
                    # A default built-in generation must not call Ollama.
                    with patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Unexpected model")):
                        page.get_by_role("button",name="Generate mechanics").click()
                        expect(page.locator("#pack")).not_to_have_value("",timeout=15000)
                        expect(page.locator("#prompt")).to_have_value(re.compile(r"World: World War VI"))
                        expect(page.locator("#result")).to_contain_text('"backend": "native"')
                        assert page.evaluate("() => JSON.parse($('pack').value).schema") == 3
                        assert page.evaluate("() => JSON.parse($('pack').value).clock.movement.length") > 0
                        assert page.evaluate("() => JSON.parse($('pack').value).activities.some(a=>a.kind==='combat')")
                    page.locator("#prompt").fill("Create an arbitrary unsupported universe")
                    page.get_by_role("button",name="Generate mechanics").click()
                    expect(page.locator("#result")).to_contain_text("Line 1:",timeout=15000)
                    # Failed generation cannot erase previously validated mechanics.
                    expect(page.locator("#pack")).not_to_have_value("")
                    page.get_by_role("button",name="Use selected starter").click()
                    expect(page.locator("#prompt")).to_have_value("World War VI")
                    page.get_by_role("button",name="Open visual editor").click()
                    expect(page.locator("#editor")).to_contain_text("Entity types")
                    page.get_by_text("Entity types",exact=True).click()
                    scan("Genesis editor desktop")
                    page.set_viewport_size({"width":390,"height":844})
                    scan("Genesis editor mobile")
                    page.set_viewport_size({"width":1200,"height":900})
                    page.get_by_role("button",name="Run 10-day trial").click()
                    expect(page.locator("#result")).to_contain_text("exact_replay",timeout=30000)
                    page.get_by_text("Simulation Testing Lab",exact=True).click()
                    page.get_by_role("button",name="Run multi-seed lab").click()
                    expect(page.locator("#lab-overview")).to_contain_text("3 seeds",timeout=30000)
                    expect(page.locator("#lab-overview")).to_contain_text("Exact replay passed")
                    expect(page.locator("#result")).to_have_text("Multi-seed lab completed.")
                    page.get_by_text("Full lab report (JSON)",exact=True).click()
                    expect(page.locator("#lab-report")).to_contain_text("stock_pressure")
                    scan("Genesis lab desktop")
                    page.set_viewport_size({"width":390,"height":844})
                    scan("Genesis lab mobile")
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2")
                    page.set_viewport_size({"width":1200,"height":900})
                    # Exercise the generic lab warning with an intentionally
                    # clustered custom type, not a hardcoded farming label.
                    clustered={"schema":1,"name":"Gathering smoke","width":8,"height":8,"capacity":16,
                               "types":[entity("robot","Robot")],
                               "groups":[group("robot",8,3,3)],
                               "rules":[rule("move","Move","robot",[effect("wander")],chance=0)]}
                    page.locator("#pack").fill(json.dumps(clustered))
                    page.get_by_role("button",name="Run multi-seed lab").click()
                    expect(page.locator("#lab-findings")).to_contain_text("robot — sustained crowding",timeout=15000)
                    expect(page.locator("#lab-report")).to_contain_text('"peak_same_cell": 8')
                    # Browser interaction uses synthetic model responses; real Ollama
                    # extraction and compilation are a separate acceptance gate.
                    contract={"checks":[{"id":"survivors","description":"Initial 60 survivors","kind":"initial_count","actor":"survivor","target":"","op":"","side":"","attribute":"","result_type":"","value":60}],"unsupported":[]}
                    compact={"checks":[{"id":"survivors","description":"Initial 60 survivors","kind":"initial_count","actor":"survivor","value":60}],"unsupported":[]}
                    page.locator("#backend").select_option("ollama")
                    with patch("evercore.genesis_architect.OllamaPlanner._chat",side_effect=[compact,apocalypse()]) as model:
                        page.get_by_role("button",name="Extract requirements").click()
                        expect(page.locator("#contract")).to_have_value(json.dumps(contract,indent=2),timeout=15000)
                        page.get_by_role("button",name="Compile and verify").click()
                        expect(page.locator("#architect-status")).to_contain_text("Sampled contract passed",timeout=30000)
                        assert model.call_count==2
                    page.get_by_text("Verification evidence",exact=True).click()
                    expect(page.locator("#architect-report")).to_contain_text('"exact_replay": true')
                    scan("Genesis architect desktop")
                    page.set_viewport_size({"width":390,"height":844})
                    scan("Genesis architect mobile")
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2")
                    page.set_viewport_size({"width":1200,"height":900})
                    page.get_by_role("button",name="Create world").click()
                    expect(page.locator("#title")).to_have_text("The Last Dawn")
                    expect(page.locator("#step-hour")).to_be_disabled()
                    expect(page.locator("#clock-speed")).to_be_disabled()
                    expect(page.locator("#map-motion")).to_have_value("smooth")
                    # Record frames from the real animation scheduler on a real
                    # engine step, not just a synthetic interpolation function.
                    page.evaluate("""() => {
                      window.motionFrames=[];const paint=paintMap;
                      paintMap=(w,now)=>{
                        paint(w,now);
                        const id=mapMotion.keys().next().value,e=w.entities.find(e=>e.id===id);
                        if(w.summary.day===1&&e){
                          const p=motionSample(e,mapMotion,now);
                          window.motionFrames.push({x:p.x,y:p.y,progress:p.progress,endX:e.x,endY:e.y});
                        }
                      };
                    }""")
                    page.get_by_role("button",name="+1 day").click()
                    expect(page.locator("#day")).to_contain_text("Day 1")
                    deadline=time.monotonic()+10
                    while not page.evaluate("() => !mapFrame && window.motionFrames.some(f=>f.progress===1)"):
                        assert time.monotonic()<deadline,"Animation did not settle"
                        time.sleep(.05)
                    frames=page.evaluate("window.motionFrames")
                    assert len({(f["x"],f["y"]) for f in frames})>=3,frames
                    assert any(0<f["progress"]<1 and (f["x"],f["y"])!=(f["endX"],f["endY"]) for f in frames),frames
                    assert (frames[-1]["x"],frames[-1]["y"])==(frames[-1]["endX"],frames[-1]["endY"]),frames
                    # Animation is a bounded observation-to-observation tween.
                    # Retargeting while moving is continuous; new/removed IDs
                    # never acquire fictional paths or resurrected sprites.
                    motion=page.evaluate("""() => {
                      const a={map_seed:"42",summary:{day:1},entities:[{id:1,type:"civilian",x:1,y:1},{id:2,type:"robot",x:3,y:3}]};
                      const b={...a,summary:{day:2},entities:[{id:1,type:"zombie",x:3,y:1},{id:3,type:"animal",x:5,y:5}]};
                      const c={...b,summary:{day:3},entities:[{id:1,type:"zombie",x:4,y:4},{id:3,type:"animal",x:5,y:5}]};
                      const pristine=JSON.stringify([a,b,c]),m=nextMotion(a,b,new Map(),100);
                      const first=motionSample(b.entities[0],m,100),mid=motionSample(b.entities[0],m,100+MOTION_MS/2),end=motionSample(b.entities[0],m,100+MOTION_MS);
                      const at=100+MOTION_MS/3,old=motionSample(b.entities[0],m,at),retarget=nextMotion(b,c,m,at),next=motionSample(c.entities[0],retarget,at);
                      const same=nextMotion(b,{...b,summary:{day:3}},m,at);
                      const spawn=motionSample(b.entities[1],m,100);
                      const reduced=nextMotion(a,b,m,100,false),rollback=nextMotion(b,a,m,100),reseed=nextMotion(a,{...b,map_seed:"43"},m,100);
                      return {first,mid,end,continuous:old.x===next.x&&old.y===next.y,
                        carried:same.get(1)===m.get(1),spawn,pruned:m.size===1&&!m.has(2)&&!m.has(3),
                        reduced:reduced.size===0,rollback:rollback.size===0,reseed:reseed.size===0,
                        untouched:JSON.stringify([a,b,c])===pristine};
                    }""")
                    assert (motion["first"]["x"],motion["first"]["y"])==(1,1),motion
                    assert (motion["mid"]["x"],motion["mid"]["y"])==(2,1),motion
                    assert (motion["end"]["x"],motion["end"]["y"],motion["end"]["moving"])==(3,1,False),motion
                    assert (motion["spawn"]["x"],motion["spawn"]["y"],motion["spawn"]["moving"])==(5,5,False),motion
                    assert all(motion[k] for k in ("continuous","carried","pruned","reduced","rollback","reseed","untouched")),motion
                    page.locator("#entities button").first.click()
                    expect(page.locator("#detail")).to_contain_text('"attrs"')
                    expect(page.locator("#entity-activity")).to_be_visible()
                    expect(page.locator("#entity-activity-list li").first).not_to_be_empty()
                    # The role resolver uses IDs, labels and movement evidence;
                    # all supported silhouettes must differ even at the same color.
                    art=page.evaluate("""() => {
                        const samples=[["zombie","Zombie",true,"zombie"],["infected_guard","Infected guard",true,"infected"],["civilian","Civilian",true,"civilian"],["horde_leader","Horde leader",true,"horde"],["zombie_hunter","Zombie hunter",true,"guard"],["farmer","Farmer",true,"farmer"],["unknown_1","Space robot",true,"robot"],["mystery_agent","Mystery agent",true,"mobile"],["mystery_object","Mystery object",false,"unknown"],["supply_cache","Supply cache",false,"cache"],["rescue_request","Rescue request",false,"request"],["alien_wolf","Alien wolf",true,"animal"],["supply_drone","Supply drone",true,"robot"]];
                        const resolved=samples.map(([id,label,mobile,expected])=>[appearanceFor({id,label},mobile),expected]);
                        const c=document.createElement("canvas");c.width=96;c.height=96;const ctx=c.getContext("2d");
                        const pictures=[...characterRoles].map(role=>{ctx.clearRect(0,0,96,96);drawCharacter(ctx,48,82,36,{id:7},role,"#91e3a2");return c.toDataURL()});
                        const pose={moving:true,facing:1,distance:2,progress:.23};
                        const animated=[...characterRoles].map((role,i)=>{ctx.clearRect(0,0,96,96);drawCharacter(ctx,48,82,36,{id:7},role,"#91e3a2",pose);return c.toDataURL()!==pictures[i]});
                        ctx.clearRect(0,0,96,96);drawAnimal(ctx,48,82,36,{id:7},"#91e3a2");const animal= c.toDataURL();
                        ctx.clearRect(0,0,96,96);drawAnimal(ctx,48,82,36,{id:7},"#91e3a2",pose);
                        const animalAnimated=animal!==c.toDataURL();
                        ctx.clearRect(0,0,96,96);drawDistantCharacter(ctx,48,82,7,{id:7},"survivor","#91e3a2",null);const distant=c.toDataURL();
                        ctx.clearRect(0,0,96,96);drawDistantCharacter(ctx,48,82,7,{id:7},"survivor","#91e3a2",pose);
                        return {resolved,distinct:new Set(pictures).size,total:pictures.length,animated,animal:animalAnimated,distant:distant!==c.toDataURL(),gaits:gaitPose("zombie",pose).stride!==gaitPose("civilian",pose).stride};
                    }""")
                    assert all(actual==expected for actual,expected in art["resolved"]),art
                    assert art["distinct"]==art["total"],art
                    assert all(art["animated"]) and art["animal"] and art["distant"] and art["gaits"],art
                    page.get_by_text("Character and object appearance",exact=True).click()
                    page.locator("#appearance-type").select_option("survivor")
                    expect(page.locator("#appearance-resolved")).to_contain_text("Survivor")
                    before_visual=page.evaluate("JSON.stringify(state.world)")
                    original_canvas=page.locator("#map").evaluate("(c) => c.toDataURL()")
                    page.locator("#appearance-style").select_option("robot")
                    expect(page.locator("#appearance-resolved")).to_contain_text("Robot / android")
                    assert page.locator("#map").evaluate("(c) => c.toDataURL()")!=original_canvas
                    assert page.evaluate("JSON.stringify(state.world)")==before_visual
                    page.locator("#appearance-style").select_option("auto")
                    expect(page.locator("#appearance-resolved")).to_contain_text("Survivor")
                    assert page.locator("#map").evaluate("(c) => c.toDataURL()")==original_canvas
                    # Same pack/seed is stable across simulation days; settings,
                    # different seeds and scene names change real terrain layouts.
                    themes=page.evaluate("""() => {
                      const types=[{id:"unknown",label:"Unknown"}];
                      const samples=[["World War VI","war"],["Zombie outbreak","outbreak"],["Farming village","village"],["Crystal valley","arcane"],["Orbital colony","space"],["Snowbound expedition","tundra"],["Desert frontier","desert"],["City district","city"],["Unknown","forest"]];
                      const resolved=samples.map(([name,expected])=>[resolveMapTheme({name,types}),expected]);
                      const w=state.world,before=JSON.stringify(w);
                      const a=JSON.stringify(buildTerrain(w)),later=JSON.stringify(buildTerrain({...w,summary:{...w.summary,day:w.summary.day+80},entities:[]}));
                      const seed=JSON.stringify(buildTerrain({...w,map_seed:"43"})),manual=JSON.stringify(buildTerrain(w,"desert"));
                      return {resolved,stable:a===later,differentSeed:a!==seed,differentTheme:a!==manual,unchanged:before===JSON.stringify(w)};
                    }""")
                    assert all(actual==expected for actual,expected in themes["resolved"]),themes
                    assert all(themes[k] for k in ("stable","differentSeed","differentTheme","unchanged")),themes
                    expect(page.locator("#map-theme-label")).to_contain_text("Overgrown abandoned city")
                    terrain_before=page.evaluate("JSON.stringify(state.world)")
                    terrain_pixels=page.locator("#map").evaluate("(c) => c.toDataURL()")
                    page.locator("#map-theme").select_option("desert")
                    expect(page.locator("#map-theme-label")).to_contain_text("Desert frontier")
                    assert page.locator("#map").evaluate("(c) => c.toDataURL()")!=terrain_pixels
                    assert page.evaluate("JSON.stringify(state.world)")==terrain_before
                    page.locator("#map-theme").select_option("auto")
                    assert page.locator("#map").evaluate("(c) => c.toDataURL()")==terrain_pixels
                    expect(page.locator("#map-view")).to_have_value("iso")
                    iso_pixels=page.locator("#map").evaluate("(c) => c.toDataURL()")
                    assert len(iso_pixels)>5000
                    page.locator("#map-view").select_option("grid")
                    expect(page.locator("#map-zoom")).to_be_disabled()
                    expect(page.locator("#map-motion")).to_be_disabled()
                    assert not page.evaluate("mapFrame"),"Tactical grid must not animate"
                    assert page.locator("#map").evaluate("(c) => c.toDataURL()")!=iso_pixels
                    page.locator("#map-view").select_option("iso")
                    page.get_by_role("button",name="Focus selected entity").click()
                    expect(page.locator("#map-zoom")).to_have_value("3")
                    page.locator("#map-zoom").select_option("1")
                    page.locator("#rules").focus()
                    expect(page.locator("#rules")).to_be_focused()
                    scan("Genesis dashboard desktop")
                    page.set_viewport_size({"width":390,"height":844})
                    scan("Genesis dashboard mobile")
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2")
                    page.emulate_media(reduced_motion="reduce")
                    expect(page.locator("#map-motion")).to_have_value("instant")
                    assert not page.evaluate("mapFrame || mapMotion.size")
                    exact_state=page.evaluate("JSON.stringify(state.world)")
                    page.locator("#map-motion").select_option("smooth")
                    expect(page.locator("#map-motion")).to_have_value("smooth")
                    assert page.evaluate("JSON.stringify(state.world)")==exact_state
                    page.reload()
                    expect(page.locator("#day")).to_contain_text("Day 1")
                    expect(page.locator("#map-motion")).to_have_value("instant")
                    assert not page.evaluate("mapFrame || mapMotion.size")
                    assert not errors,errors
                    # A separate fresh world exercises the live clock while
                    # retaining the original daily-world browser acceptance.
                    timed=GenesisStudio(Path(d)/"timed.db")
                    with make_server(timed,0,genesis=True) as server2:
                        thread2=threading.Thread(target=server2.serve_forever,daemon=True);thread2.start()
                        try:
                            page2=browser.new_page(viewport={"width":1200,"height":900},bypass_csp=bool(args.axe_script))
                            errors2=[];page2.on("pageerror",lambda e:errors2.append(str(e)))
                            page2.goto(f"http://127.0.0.1:{server2.server_port}/")
                            pack={"schema":1,"name":"Hourly courier","width":16,"height":8,"capacity":12,
                                  "types":[entity("courier","Courier"),entity("depot","Depot")],
                                  "groups":[group("courier",1,0,1),group("depot",1,10,1)],
                                  "rules":[rule("walk","Travel to depot","courier",[effect("approach")],target="depot",radius=16)]}
                            page2.locator("#pack").fill(json.dumps(pack))
                            page2.locator("#living-clock").click()
                            expect(page2.locator("#result")).to_contain_text("Living clock enabled")
                            expect(page2.locator("#editor")).to_contain_text("Living clock schedules")
                            page2.get_by_role("button",name="Create world").click()
                            expect(page2.locator("#day")).to_have_text("Day 0 · 00:00 · Paused")
                            page2.get_by_role("button",name="+1 hour").click()
                            expect(page2.locator("#day")).to_contain_text("01:00")
                            assert page2.evaluate("() => state.world.entities[0].x")==0
                            page2.get_by_role("button",name="+1 hour").click()
                            expect(page2.locator("#day")).to_contain_text("02:00")
                            assert page2.evaluate("() => state.world.entities[0].x")==1
                            assert page2.evaluate("() => mapMotion.size")>0
                            expect(page2.locator("#rules")).to_contain_text("every 2h")
                            expect(page2.locator("#events")).to_contain_text("02:00")
                            page2.locator("#clock-speed").select_option("5")
                            deadline=time.monotonic()+5
                            while not page2.evaluate("() => state.speed===5"):
                                assert time.monotonic()<deadline,"Speed setting not applied"
                                time.sleep(.05)
                            page2.get_by_role("button",name="Run",exact=True).click()
                            expect(page2.locator("#day")).to_contain_text("Running")
                            timed.tick()
                            expect(page2.locator("#day")).to_contain_text("07:00")
                            assert page2.evaluate("() => state.world.entities[0].x")==3
                            page2.get_by_role("button",name="Pause").click()
                            expect(page2.locator("#day")).to_contain_text("Paused")
                            page2.reload()
                            expect(page2.locator("#day")).to_contain_text("07:00")
                            assert not errors2,errors2
                            page2.close()
                        finally:server2.shutdown();thread2.join()
                    # Real effects and dialogue on a separate opt-in schema-3 world.
                    agents=GenesisStudio(Path(d)/"agents.db")
                    with make_server(agents,0,genesis=True) as server3:
                        thread3=threading.Thread(target=server3.serve_forever,daemon=True);thread3.start()
                        try:
                            page3=browser.new_page(viewport={"width":1200,"height":900})
                            errors3=[];page3.on("pageerror",lambda e:errors3.append(str(e)))
                            page3.goto(f"http://127.0.0.1:{server3.server_port}/")
                            encounter={"schema":1,"name":"Fictional interaction","width":8,"height":8,"capacity":8,
                                       "types":[entity("guard","Guard",attr("health",50),attr("grain",0)),entity("visitor","Visitor",attr("health",5)),
                                                entity("market","Market",attr("grain",12))],
                                       "groups":[group("guard",1,2,2),group("visitor",1,3,2),group("market",1,2,2)],
                                       "rules":[rule("hit","Abstract hit","guard",[effect("add","health",-8,side="target")],target="visitor",radius=1),
                                                rule("talk","Conversation","guard",[effect("emit")],target="visitor",radius=1),
                                                rule("stock","Receive supplies","guard",[effect("transfer","grain",2,side="target")],target="market",radius=0)]}
                            page3.locator("#pack").fill(json.dumps(encounter))
                            page3.locator("#living-agents").click()
                            expect(page3.locator("#result")).to_contain_text("Living Agents enabled")
                            expect(page3.locator("#editor")).to_contain_text("Living Agents interactions")
                            page3.get_by_role("button",name="Create world").click()
                            expect(page3.locator("#interactions")).to_contain_text("No recorded interactions yet")
                            page3.get_by_role("button",name="+1 hour").click()
                            expect(page3.locator("#interactions")).to_contain_text("−5 health")
                            assert page3.evaluate("() => state.world.entities[1].attrs.health===0")
                            assert page3.evaluate("() => mapCues.some(c=>c.activity.kind==='combat'&&c.activity.amount===5)")
                            # Check genuine rendered pixels using the same recorded
                            # event and precise simulated cue time, not a mock animation.
                            assert page3.evaluate("""() => {
                                const canvas=document.createElement('canvas');canvas.width=960;canvas.height=720;
                                const ctx=canvas.getContext('2d'),w=state.world,a=w.activities[0];
                                isoMap(ctx,w,1,null,'auto',new Map(),300,[]);const plain=canvas.toDataURL();
                                isoMap(ctx,w,1,null,'auto',new Map(),300,[{activity:a,start:0,duration:950}]);
                                const active=activityPoses([{activity:a,start:0,duration:950}],300,(x,y)=>[x-y,x+y]);
                                const guard=w.entities[0],visitor=w.entities[1],market=w.entities[2];
                                const attack=currentActivity(guard,active),hit=currentActivity(visitor,active);
                                const before=JSON.stringify(w.entities),positions=new Map(w.entities.map(e=>[e.id,{moving:false}]));
                                const slots=cellSlots([guard,market],positions,active,new Map([["guard","guard"],["market","market"]]),guard.id);
                                const distinct=slots[0].entity.id===market.id&&slots[0].dx===0&&slots[0].dy===0&&
                                    Math.hypot(slots[1].dx,slots[1].dy)>0&&slots.every(x=>Math.abs(x.dx)<=.5&&Math.abs(x.dy)<=.5);
                                const uniform=guardUniform(palette[0]),enemy=guardUniform(palette[1]);
                                return plain!==canvas.toDataURL()&&attack?.action==="attack"&&hit?.action==="hit"&&
                                    currentActivity({...guard,x:guard.x+1},active)===null&&currentActivity({...guard,type:"visitor"},active)===null&&distinct&&
                                    uniform.shirt!==enemy.shirt&&uniform.marks!==enemy.marks&&before===JSON.stringify(w.entities);
                            }""")
                            page3.get_by_role("button",name="+1 hour").click()
                            expect(page3.locator("#interactions")).to_contain_text("My health: 50.")
                            expect(page3.locator("#interactions")).to_contain_text("My health: 0.")
                            assert page3.evaluate("() => mapCues.some(c=>c.activity.kind==='conversation')")
                            page3.locator("#entities button").first.click()
                            expect(page3.locator("#entity-activity-list")).to_contain_text("My health: 0.")
                            page3.reload()
                            expect(page3.locator("#interactions")).to_contain_text("My health: 0.")
                            assert page3.evaluate("() => mapCues.length===0")
                            for hour in range(3,7):
                                page3.get_by_role("button",name="+1 hour").click()
                                expect(page3.locator("#day")).to_contain_text(f"{hour:02d}:00")
                            expect(page3.locator("#interactions")).to_contain_text("recorded chat 2")
                            expect(page3.locator("#interactions")).to_contain_text("Earlier retained interactions")
                            page3.get_by_role("button",name="+1 day").click()
                            expect(page3.locator("#day")).to_contain_text("Day 1")
                            expect(page3.locator("#interactions")).to_contain_text("transferred 2 grain")
                            assert page3.evaluate("""() => {
                              const w=state.world,a=w.activities.find(a=>a.kind==="exchange");
                              const active=activityPoses([{activity:a,start:0,duration:950}],300,(x,y)=>[x-y,x+y]);
                              return w.entities[0].attrs.grain===2&&w.entities[2].attrs.grain===10&&
                                currentActivity(w.entities[2],active)?.action==="give"&&currentActivity(w.entities[0],active)?.action==="receive";
                            }""")
                            assert not errors3,errors3
                            page3.close()
                        finally:server3.shutdown();thread3.join()
                    # Schema 4 is explicit and tested independently of all earlier formats.
                    minds=GenesisStudio(Path(d)/"minds.db")
                    with make_server(minds,0,genesis=True) as server4:
                        thread4=threading.Thread(target=server4.serve_forever,daemon=True);thread4.start()
                        try:
                            page4=browser.new_page(viewport={"width":1200,"height":900},bypass_csp=bool(args.axe_script))
                            errors4=[];page4.on("pageerror",lambda e:errors4.append(str(e)))
                            page4.goto(f"http://127.0.0.1:{server4.server_port}/")
                            page4.locator("#clock-mode").select_option("minds")
                            page4.locator("#prompt").fill("Crystal workshop")
                            with patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Unexpected model")):
                                page4.get_by_role("button",name="Generate mechanics").click()
                                expect(page4.locator("#result")).to_contain_text('"backend": "native"',timeout=15000)
                                assert page4.evaluate("() => JSON.parse($('pack').value).schema") == 4
                            courier={"schema":1,"name":"Mind browser","width":8,"height":8,"capacity":8,
                                     "types":[entity("courier","Courier",attr("charge",0)),entity("depot","Depot",attr("charge",20))],
                                     "groups":[group("courier",2,1,2),group("depot",1,6,2)],
                                     "rules":[rule("chat","Conversation","courier",[effect("emit")],target="courier",radius=2,priority=90),
                                              rule("route","Travel to depot","courier",[effect("approach")],target="depot",radius=8,priority=50)]}
                            page4.locator("#pack").fill(json.dumps(courier))
                            page4.locator("#autonomous-minds").click()
                            expect(page4.locator("#result")).to_contain_text("Autonomous Minds enabled")
                            page4.get_by_text("Autonomous Minds types",exact=True).click()
                            expect(page4.get_by_role("checkbox",name="Courier")).to_be_checked()
                            expect(page4.get_by_role("checkbox",name="Depot")).not_to_be_checked()
                            scan("Genesis minds editor",page4)
                            page4.get_by_role("button",name="Create world").click()
                            page4.locator("#entities button").first.click()
                            expect(page4.locator("#mind-traits")).to_contain_text("curiosity")
                            expect(page4.locator("#mind-attributes")).to_contain_text("charge: 0")
                            expect(page4.locator("#mind-goal")).to_contain_text("idle")
                            traits=page4.locator("#mind-traits li").all_inner_texts()
                            assert len(traits)==4 and all(traits),traits
                            for hour in (1,2):
                                page4.get_by_role("button",name="+1 hour").click()
                                expect(page4.locator("#day")).to_contain_text(f"{hour:02d}:00")
                            expect(page4.locator("#mind-goal")).to_contain_text("Travel to depot")
                            expect(page4.locator("#mind-goal")).to_contain_text("moved")
                            expect(page4.locator("#mind-relations")).to_contain_text("affinity +2")
                            expect(page4.locator("#mind-memory")).to_contain_text("conversation")
                            assert page4.evaluate("() => state.world.entities[0].x===2 && !('memory' in state.world.minds[0])")
                            scan("Genesis minds inspector",page4)
                            page4.set_viewport_size({"width":390,"height":844})
                            scan("Genesis minds mobile",page4)
                            assert page4.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2")
                            page4.reload()
                            page4.locator("#entities button").first.click()
                            expect(page4.locator("#mind-traits li")).to_have_text(traits)
                            expect(page4.locator("#mind-relations")).to_contain_text("affinity +2")
                            expect(page4.locator("#mind-memory")).to_contain_text("conversation")
                            assert not errors4,errors4
                            page4.close()
                        finally:server4.shutdown();thread4.join()
                    navigation=GenesisStudio(Path(d)/"navigation.db")
                    with make_server(navigation,0,genesis=True) as server5:
                        thread5=threading.Thread(target=server5.serve_forever,daemon=True);thread5.start()
                        try:
                            page5=browser.new_page(viewport={"width":1200,"height":900},bypass_csp=bool(args.axe_script))
                            errors5=[];page5.on("pageerror",lambda e:errors5.append(str(e)))
                            page5.goto(f"http://127.0.0.1:{server5.server_port}/")
                            page5.locator("#clock-mode").select_option("navigation")
                            page5.locator("#prompt").fill("Crystal workshop")
                            with patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Unexpected model")):
                                page5.get_by_role("button",name="Generate mechanics").click()
                                expect(page5.locator("#result")).to_contain_text('"backend": "native"',timeout=15000)
                            assert page5.evaluate("() => JSON.parse($('pack').value).schema") == 5
                            detour={"schema":1,"name":"Browser detour","width":8,"height":7,"capacity":12,
                                      "types":[entity("courier","Courier",attr("charge",0)),entity("depot","Depot")],
                                      "groups":[group("courier",1,1,3),group("depot",1,5,3)],
                                      "rules":[rule("route","Travel to depot","courier",[effect("approach")],target="depot",radius=16,priority=90)]}
                            page5.locator("#pack").fill(json.dumps(detour))
                            page5.locator("#navigation").click()
                            expect(page5.locator("#result")).to_contain_text("Intelligent Navigation enabled")
                            page5.get_by_text("Navigation terrain",exact=True).click()
                            page5.get_by_label("Impassable cells (JSON)").fill("[[3,2],[3,3],[3,4]]")
                            page5.get_by_label("Road cells (JSON)").fill("[]")
                            page5.get_by_role("button",name="Validate",exact=True).click()
                            expect(page5.locator("#result")).to_have_text("Validated")
                            scan("Genesis navigation editor",page5)
                            page5.get_by_role("button",name="Create world").click()
                            page5.locator("#entities button").first.click()
                            expect(page5.locator("#mind-route")).to_contain_text("no destination")
                            for hour in (1,2):
                                page5.get_by_role("button",name="+1 hour").click()
                                expect(page5.locator("#day")).to_contain_text(f"{hour:02d}:00")
                            expect(page5.locator("#mind-route")).to_contain_text("reachable · 7 remaining")
                            assert page5.evaluate("""() => {
                              const w=state.world,route=selectedRoute.cells,blocked=new Set(w.spec.terrain.blocked.map(p=>p.join(",")));
                              return route.length===8&&route.every(p=>!blocked.has(p.join(",")))&&route.some(p=>p[1]!==3)&&route.at(-1).join(",")==="5,3";
                            }""")
                            page5.locator("#map-view").select_option("grid")
                            scan("Genesis navigation grid",page5)
                            page5.locator("#map-view").select_option("iso")
                            page5.evaluate("() => window.navBefore=state.world")
                            page5.get_by_role("button",name="+1 day").click()
                            expect(page5.locator("#day")).to_contain_text("Day 1")
                            expect(page5.locator("#mind-route")).to_contain_text("arrived")
                            assert page5.evaluate("""() => {
                              const w=state.world,m=nextMotion(window.navBefore,w,new Map(),0,true).get(1);
                              const blocked=new Set(w.spec.terrain.blocked.map(p=>p.join(",")));
                              return m?.points?.length===8&&m.points.every((p,i)=>!blocked.has(p.join(","))&&
                               (!i||Math.abs(p[0]-m.points[i-1][0])+Math.abs(p[1]-m.points[i-1][1])===1))&&m.points.at(-1).join(",")==="5,3";
                            }""")
                            page5.set_viewport_size({"width":390,"height":844})
                            scan("Genesis navigation mobile",page5)
                            assert page5.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2")
                            page5.reload()
                            page5.locator("#entities button").first.click()
                            expect(page5.locator("#mind-route")).to_contain_text("arrived")
                            assert not errors5,errors5
                            page5.close()
                        finally:server5.shutdown();thread5.join()
                    browser.close()
            finally:server.shutdown();thread.join()
    assert not violations,violations
    print("Genesis browser acceptance passed" + (" / automated axe scan" if args.axe_script else ""))
if __name__=="__main__":main()
