"""Optional live Chromium smoke for the visual scenario editor (test-only Playwright)."""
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
                    page.get_by_role("button",name="Validate JSON").click()
                    expect(page.locator("#scenario-status")).to_have_text("Valid scenario")
                    page.get_by_role("button",name="Create authored world").click()
                    expect(page.locator("#world-title")).to_have_text("The Copper Vale")
                    assert not errors,errors
                    browser.close()
            finally:server.shutdown();thread.join()

if __name__=="__main__":main()
