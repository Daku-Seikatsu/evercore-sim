"""Optional offline browser smoke for standalone HTML reports (test-only Playwright)."""
import argparse
import tempfile
from pathlib import Path

from evercore import Scenario, TownSpec, World
from evercore.cli import main as evercore_main
from evercore.storage import WorldStore


def inspect(page, path):
    page.goto(path.resolve().as_uri())
    data = page.locator("#data").evaluate("node => JSON.parse(node.textContent)")
    events = page.locator("#events button")
    recent = data["recent"]
    assert events.locator("strong").all_text_contents() == [e["summary"] for e in reversed(recent)]
    search = page.get_by_label("Search events")
    kind = page.get_by_label("Event type")
    sample = recent[-1]
    query = sample["summary"][:16]
    search.fill(query)
    expected = [e["summary"] for e in reversed(recent) if query.lower() in e["summary"].lower()]
    assert events.locator("strong").all_text_contents() == expected
    kind.select_option(sample["kind"])
    expected = [e["summary"] for e in reversed(recent) if e["kind"] == sample["kind"] and query.lower() in e["summary"].lower()]
    assert events.locator("strong").all_text_contents() == expected
    search.fill("no-match-synthetic-query-923")
    assert events.count() == 0
    assert page.locator("#events").inner_text() == "No matching events."
    search.fill("")
    kind.select_option("")
    search.focus()
    for _ in range(5):
        page.keyboard.press("Tab")
        if events.first.evaluate("node => document.activeElement === node"):
            break
    else:
        raise AssertionError("First event is not reachable by keyboard")
    page.keyboard.press("Enter")
    detail = page.locator("#detail")
    assert detail.locator("h3").inner_text() == sample["summary"]
    assert detail.get_attribute("aria-live") == "polite"
    chain_ids = [int(text.split()[0][1:]) for text in detail.locator(".chain small").all_text_contents()]
    assert chain_ids == sorted(set(chain_ids)) and sample["id"] in chain_ids
    if data["stories"]:
        story = data["stories"][0]
        page.locator("#stories button").first.click()
        outcome = next(e for e in data["events"] if e["id"] == story["outcome"])
        assert detail.locator("h3").inner_text() == outcome["summary"]
    failures = []
    for width in (320, 390, 1280):
        page.set_viewport_size({"width": width, "height": 900})
        overflows = page.evaluate('''() => {
            const nodes = [document.documentElement, ...document.querySelectorAll(
                'main,h1,.town,.split,.panel,.scroll,.event,.controls,input,select')];
            return nodes.filter(e => e.scrollWidth > e.clientWidth + 1).map(e =>
                [e.id || e.className || e.tagName, e.clientWidth, e.scrollWidth]);
        }''')
        print(f"{path.name} {width}px: {'overflow ' + repr(overflows[:8]) if overflows else 'pass'}")
        if overflows:
            failures.append((path.name, width, overflows[:8]))
    return failures


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser-executable", help="Optional local Chromium/Edge executable")
    args = parser.parse_args()
    examples = Path(__file__).resolve().parents[1] / "examples"
    with tempfile.TemporaryDirectory() as d:
        report = Path(d) / "long-labels.html"
        world = World(Scenario("W" * 80, (TownSpec("A" * 80, 7), TownSpec("B" * 80, 7)), drought_chance=100, raid_chance=100))
        world.advance(30)
        database = Path(d) / "world.db"
        WorldStore(database).create(world, now=100)
        assert evercore_main(["report", str(database), str(report)]) == 0
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.browser_executable)
            context = browser.new_context(offline=True)
            context.route("http://**/*", lambda route: route.abort())
            context.route("https://**/*", lambda route: route.abort())
            page = context.new_page()
            errors, requests, failures = [], [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: requests.append(request.url) if request.url.startswith(("http://", "https://")) else None)
            for path in (examples / "world-inspector.html", examples / "prompt-world-inspector.html", report):
                failures.extend(inspect(page, path))
            browser.close()
            assert not errors, errors
            assert not requests, requests
            assert not failures, failures
    print("Standalone offline inspector smoke passed.")


if __name__ == "__main__":
    main()
