"""Live Chromium acceptance for Genesis generation, editor, and persistence."""
import argparse
import json
import re
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch
from evercore.genesis_planner import apocalypse, entity, group, rule, effect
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
                    def scan(label):
                        if not args.axe_script:return
                        page.add_script_tag(path=str(args.axe_script.resolve()))
                        report=page.evaluate("""async () => { const r=await axe.run(document,{runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa"]}}); return {passes:r.passes.length,incomplete:r.incomplete.map(x=>x.id),violations:r.violations.map(x=>({id:x.id,nodes:x.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))}; }""")
                        print(label,json.dumps(report),flush=True)
                        assert report["passes"],"Empty axe result"
                        violations.extend(report["violations"])
                    scan("Genesis creator desktop")
                    expect(page.locator("#backend")).to_have_value("native")
                    expect(page.locator("#model")).not_to_be_visible()
                    # A default built-in generation must not call Ollama.
                    with patch("evercore.genesis_planner.OllamaPlanner",side_effect=AssertionError("Unexpected model")):
                        page.get_by_role("button",name="Generate mechanics").click()
                        expect(page.locator("#pack")).not_to_have_value("",timeout=15000)
                        expect(page.locator("#prompt")).to_have_value(re.compile(r"World: World War VI"))
                        expect(page.locator("#result")).to_contain_text('"backend": "native"')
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
                    page.get_by_role("button",name="+1 day").click()
                    expect(page.locator("#day")).to_contain_text("Day 1")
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
                        return {resolved,distinct:new Set(pictures).size,total:pictures.length};
                    }""")
                    assert all(actual==expected for actual,expected in art["resolved"]),art
                    assert art["distinct"]==art["total"],art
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
                    page.reload()
                    expect(page.locator("#day")).to_contain_text("Day 1")
                    assert not errors,errors
                    browser.close()
            finally:server.shutdown();thread.join()
    assert not violations,violations
    print("Genesis browser acceptance passed" + (" / automated axe scan" if args.axe_script else ""))
if __name__=="__main__":main()
