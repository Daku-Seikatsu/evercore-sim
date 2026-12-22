"""Optional live Chromium smoke for the visual scenario editor (test-only Playwright)."""
import json
import tempfile
import threading
from pathlib import Path
from evercore.studio import Studio, make_server

def main():
    from playwright.sync_api import sync_playwright, expect
    with tempfile.TemporaryDirectory() as d:
        studio=Studio(Path(d)/"world.db")
        with make_server(studio,0) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch()
                    page=browser.new_page(viewport={"width":1200,"height":900})
                    errors=[]
                    page.on("pageerror",lambda error:errors.append(str(error)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    page.keyboard.press("Tab")
                    expect(page.get_by_role("link",name="Skip to main content")).to_be_focused()
                    page.keyboard.press("Enter")
                    expect(page.locator("#main")).to_be_focused()
                    page.get_by_text("Advanced scenario editor",exact=True).click()
                    page.get_by_role("button",name="Open visual editor").click()
                    expect(page.locator("#scenario-form")).to_be_visible()
                    page.get_by_role("button",name="Add resource",exact=True).click()
                    expect(page.locator("#scenario-form fieldset").filter(has_text="Resource 3")).to_be_visible()
                    page.get_by_label("Stable authored professions").check()
                    page.get_by_role("button",name="Validate JSON").click()
                    expect(page.locator("#scenario-status")).to_have_text("Valid scenario")
                    # Exercise malformed authoring and preserve the valid input.
                    area=page.locator("#authored-scenario")
                    valid=area.input_value()
                    area.fill("{invalid")
                    page.get_by_role("button",name="Validate JSON").click()
                    expect(page.locator("#scenario-status")).not_to_have_text("Valid scenario")
                    scenario=json.loads(valid)
                    scenario["name"]="<img src=x onerror=alert(1)>"
                    scenario["spatial_enabled"]=True
                    scenario["adventure_enabled"]=True
                    area.fill(json.dumps(scenario))
                    page.get_by_role("button",name="Validate JSON").click()
                    expect(page.locator("#scenario-status")).to_have_text("Valid scenario")
                    page.set_viewport_size({"width":390,"height":844})
                    page.get_by_role("button",name="Open visual editor").click()
                    expect(page.locator("#scenario-form")).to_be_visible()
                    page.keyboard.press("Tab")
                    assert page.evaluate("document.activeElement !== document.body")
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2"),"mobile horizontal overflow"

                    page.get_by_role("button",name="Create authored world").click()
                    expect(page.locator("#world-title")).to_have_text("<img src=x onerror=alert(1)>")
                    assert page.locator("#world-title img").count()==0
                    expect(page.get_by_role("heading",level=1)).to_have_text(scenario["name"])
                    expect(page.locator("#agents-tab")).to_have_attribute("aria-pressed","true")
                    resident=page.locator("#adventure-controls").get_by_role("spinbutton",name="Resident ID")
                    resident.fill("12")
                    resident.focus()
                    # Advance outside the browser to exercise a real background poll,
                    # rather than moving focus to a step button.
                    with studio.lock:
                        studio.advance(1)
                    expect(page.locator("#clock")).to_have_text("Day 1")
                    expect(resident).to_have_value("12")
                    expect(resident).to_be_focused()
                    town=page.locator("#nodes button").first
                    town.focus()
                    town_key=town.get_attribute("data-focus-key")
                    with studio.lock:
                        studio.advance(1)
                    expect(page.locator("#clock")).to_have_text("Day 2")
                    expect(page.locator(f'[data-focus-key="{town_key}"]')).to_be_focused()
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2"),"dashboard mobile horizontal overflow"
                    page.set_viewport_size({"width":1200,"height":900})
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2"),"dashboard desktop horizontal overflow"
                    assert not errors,errors
                    browser.close()
            finally:server.shutdown();thread.join()

if __name__=="__main__":main()
