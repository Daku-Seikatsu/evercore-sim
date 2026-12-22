"""Automated accessibility regression scan; not a WCAG certification."""
import argparse
import json
import tempfile
import threading
from pathlib import Path

from evercore.studio import Studio, make_server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--axe-script", required=True, type=Path)
    args = parser.parse_args()
    from playwright.sync_api import expect, sync_playwright

    violations = []
    with tempfile.TemporaryDirectory() as d:
        studio = Studio(Path(d) / "world.db")
        with make_server(studio, 0) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch()
                    # Only this disposable scanner context bypasses CSP to inject
                    # a local, pinned test library. The browser smoke uses real CSP.
                    page = browser.new_page(viewport={"width": 1200, "height": 900},
                                            bypass_csp=True)
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    page.add_script_tag(path=str(args.axe_script.resolve()))

                    def scan(label):
                        report = page.evaluate("""async () => {
                          const result = await axe.run(document, {
                            runOnly: {type: 'tag', values: [
                              'wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] }
                          });
                          return {passes: result.passes.length,
                            incomplete: result.incomplete.map(r => r.id),
                            violations: result.violations.map(r => ({
                              id: r.id, impact: r.impact,
                              nodes: r.nodes.map(n => ({
                                target: n.target, summary: n.failureSummary
                              }))
                            }))};
                        }""")
                        print(label, json.dumps(report), flush=True)
                        if not report["passes"]:
                            raise RuntimeError("No accessibility checks passed; audit invalid")
                        violations.extend((label, violation) for violation in report["violations"])

                    scan("creator desktop")
                    page.set_viewport_size({"width": 390, "height": 844})
                    scan("creator mobile")
                    page.get_by_text("Advanced scenario editor", exact=True).click()
                    page.get_by_role("button", name="Open visual editor").click()
                    expect(page.locator("#scenario-form")).to_be_visible()
                    scan("editor mobile")
                    page.set_viewport_size({"width": 1200, "height": 900})
                    scan("editor desktop")
                    page.get_by_role("button", name="Create authored world").click()
                    expect(page.locator("#agents-tab")).to_have_attribute("aria-pressed", "true")
                    scan("dashboard desktop")
                    page.set_viewport_size({"width": 390, "height": 844})
                    scan("dashboard mobile")
                    browser.close()
            finally:
                server.shutdown()
                thread.join()
    if violations:
        raise SystemExit(f"Accessibility scan failed: {len(violations)} rule/view violations")
    print("Automated accessibility scan passed; incomplete checks require manual review")


if __name__ == "__main__":
    main()
