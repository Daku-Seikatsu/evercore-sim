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
                    assert not errors,errors
                    browser.close()
            finally:server.shutdown();thread.join()

if __name__=="__main__":main()
