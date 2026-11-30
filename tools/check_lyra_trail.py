"""Exercise the real sword-trail function with controlled world-space blade poses.

Run a local static server, then:
uv run --python 3.12 --with playwright python tools/check_lyra_trail.py http://127.0.0.1:8000/

Requires installed Chrome. Uses the repository's function and the game's Three.js
in an isolated scene. Covers trail lifecycle boundaries; gameplay timing and
visual appearance are checked separately by check_lyra_attacks.py and screenshots.
"""
import argparse
import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]


async def main(url, output):
    html = (ROOT / "index.html").read_text()
    start = html.index("function bladeTrailStep(f) {")
    end = html.index("\nfunction fighterFX", start)
    source = html[start:end]
    errors = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            channel="chrome", headless=True,
            args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"],
        )
        try:
            page = await browser.new_page(
                viewport={"width": 844, "height": 390},
                is_mobile=True, has_touch=True,
            )
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route(url, lambda route: route.fulfill(body=html, content_type="text/html"))
            await page.goto(url)
            await page.wait_for_function("window.__ready === true", timeout=120000)
            checks = await page.evaluate("""source => {
                const THREE = __dbg.THREE, scene = new THREE.Scene();
                const game = {hitstop: 0, ult: null};
                const base = new THREE.Vector3(0, 1, 0), tip = new THREE.Vector3(.7, 1, 0);
                const fighter = {
                    x: 0, y: 0, t: .12, state: 'atk', moveName: 'jab',
                    move: {a: .10, b: .8}, facing: 1,
                    swordBase: {getWorldPosition: vector => vector.copy(base)},
                    swordTip: {getWorldPosition: vector => vector.copy(tip)},
                };
                const api = new Function('THREE', 'game', 'poseDT', 'sfx', 'scene',
                    source + ';return {step:bladeTrailStep,setDT(value){poseDT=value}}'
                )(THREE, game, 1 / 30, () => {}, scene);
                const checks = [], step = () => api.step(fighter);
                const check = (ok, message) => {
                    if (!ok) throw new Error(message);
                    checks.push(message);
                };
                const trail = () => fighter.bladeTrail;

                step();
                check(trail().points.length === 1 && !trail().mesh.visible,
                    'First sample creates no origin triangle');
                fighter.t += 1 / 30;
                tip.set(.7 * Math.cos(122 * Math.PI / 180), 1 + .7 * Math.sin(122 * Math.PI / 180), 0);
                step();
                check(trail().points.length === 2 && trail().mesh.visible,
                    'A 36.7 m/s blade swing at 30 fps retains its ribbon');

                game.hitstop = .1; fighter.t += 1 / 30; tip.x += .1; step();
                check(trail().points[0].b.equals(tip),
                    'First hitstop contact samples the actual blade tip');
                const heldClock = trail().clock, heldTip = trail().points[0].b.clone();
                tip.x += .2; step();
                check(trail().clock === heldClock && trail().points[0].b.equals(heldTip),
                    'Unchanged hitstop pose preserves the ribbon and fade clock');
                game.hitstop = 0;

                fighter.moveName = 'cross'; fighter.t = .14; step();
                check(trail().points.length === 1, 'Different cuts discard the previous segment');
                fighter.t += 1 / 30; tip.x += .1; step(); fighter.t = .10; step();
                check(trail().points.length === 1, 'Restarting the same move does not bridge poses');
                fighter.t += 1 / 30; tip.x += .1; step();
                fighter.x += 2; base.x += 2; tip.x += 2; fighter.t += 1 / 30; step();
                check(trail().points.length === 1, 'A network position correction does not create a bridge');
                fighter.t += 1 / 30; tip.x += .1; step(); fighter.facing = -1; step();
                check(trail().points.length === 1, 'Facing reversal starts a fresh ribbon');

                fighter.state = 'domain'; game.ult = {f: fighter, t: .4}; step();
                fighter.t += 1 / 30; game.ult.t = .44; tip.x += .1; step();
                check(trail().points.length === 2, 'Samples within one ultimate cut connect');
                game.ult.t = .85; step();
                check(trail().points.length === 1, 'Separate ultimate cuts do not connect');
                fighter.t += 1 / 30; game.ult.t = .89; tip.x += .1; step();
                game.ult.t = 1.0; step();
                check(trail().points.length === 0 && !trail().mesh.visible,
                    'The actual ultimate clip boundary clears a ribbon between hit windows');
                game.ult.t = 1.15; step(); game.ult.t = 1.19; tip.x += .1; step();
                fighter.state = 'idle'; game.ult = null;
                for (let i = 0; i < 3; i++) { fighter.t += 1 / 30; step(); }
                check(trail().points.length === 0 && !trail().mesh.visible &&
                    trail().mesh.geometry.drawRange.count === 0,
                    'The ribbon and draw range expire within 100 ms of the last sample');

                // Stress a long stream at 240 Hz: samples must reuse one bounded mesh.
                const mesh = trail().mesh, capacity = mesh.geometry.attributes.position.count / 2;
                fighter.state = 'atk'; fighter.moveName = 'jab'; fighter.t = .12;
                fighter.move.b = 10; api.setDT(1 / 240);
                let bounded = true, finite = true;
                for (let i = 0; i < 240; i++) {
                    fighter.t += 1 / 240;
                    tip.set(base.x + .7 * Math.cos(i * .07), base.y + .7 * Math.sin(i * .07), 0);
                    step();
                    bounded &&= trail().mesh === mesh && trail().points.length <= capacity &&
                        mesh.geometry.drawRange.count <= mesh.geometry.index.count;
                    finite &&= Array.from(mesh.geometry.attributes.position.array).every(Number.isFinite);
                }
                check(bounded && capacity <= 18 && scene.children.length === 1,
                    'A sustained high-rate stream reuses one bounded mobile-sized mesh');
                check(finite, 'All streamed trail coordinates remain finite');
                scene.remove(mesh); mesh.geometry.dispose(); mesh.material.dispose();
                return checks;
            }""", source)
            result = {"checks": checks, "errors": errors}
            print(json.dumps(result, indent=2))
            if output:
                output.write_text(json.dumps(result, indent=2) + "\n")
            assert not errors, errors
        finally:
            await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:8000/")
    parser.add_argument("--out", type=Path, help="Optional JSON results file")
    args = parser.parse_args()
    asyncio.run(main(args.url.rstrip("/") + "/", args.out))
