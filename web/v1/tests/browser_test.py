"""Firefox Marionette checks of the real preview, including authenticated 3D."""
import argparse
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import tempfile
import time

from http_test import Client, WEB, preview


class Browser:
    def __init__(self, sock):
        self.sock = sock
        self.stream = sock.makefile("rb")
        self.sequence = 0
        assert self.receive()["marionetteProtocol"] == 3
        self.call("WebDriver:NewSession", {"capabilities": {"alwaysMatch": {}}})

    def receive(self):
        prefix = b""
        while (char := self.stream.read(1)) != b":":
            if not char or not char.isdigit() or len(prefix) >= 9:
                raise ValueError("Invalid Marionette packet")
            prefix += char
        return json.loads(self.stream.read(int(prefix)))

    def call(self, name, args=None):
        self.sequence += 1
        payload = json.dumps([0, self.sequence, name, args or {}]).encode()
        self.sock.sendall(str(len(payload)).encode() + b":" + payload)
        mode, sequence, error, result = self.receive()
        assert mode == 1 and sequence == self.sequence
        if error:
            raise ValueError((name, error))
        return result

    def js(self, code, *args):
        return self.call("WebDriver:ExecuteScript", {"script": code, "args": list(args)})["value"]

    def async_js(self, code, *args):
        return self.call("WebDriver:ExecuteAsyncScript", {"script": code, "args": list(args)})["value"]

    def visit(self, url):
        self.call("WebDriver:Navigate", {"url": url})

    def wait(self, code, *, seconds=25):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            result = self.js(code)
            if result:
                return result
            time.sleep(.25)
        raise AssertionError(self.js("return document.querySelector('[data-view-message]')?.textContent ?? document.title"))

    def screenshot(self, path, full=False):
        result = self.call("WebDriver:TakeScreenshot", {"full": full})
        path.write_bytes(base64.b64decode(result["value"]))


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def viewer_state(browser, data, frame, site=None):
    model = next(row for row in data["frames"] if row["id"] == frame)
    member_ids = [row["pocket"] for row in (site or {}).get("members", []) if row["frame"] == model["index"]]
    chosen = [row for row in model["pockets"] if row["id"] in member_ids]
    residues = {row["uid"]: row["atoms"] for row in model["membrane"]}
    associated = {atom for row in chosen for uid in row["interface_uids"] for atom in residues[uid]}
    pockets = {atom for row in chosen for atom in row["atoms"]} - associated
    reference = {atom for atoms in residues.values() for atom in atoms} - associated - pockets
    expected = {"viewerState": "molstar", "renderedFrame": frame, "renderedAtoms": str(model["atom_count"]),
                "selectedPockets": " ".join(member_ids), "referenceAtoms": str(len(reference)),
                "pocketAtoms": str(len(pockets)), "interfaceAtoms": str(len(associated))}
    browser.wait("const p=document.querySelector('[data-molecular]')?.dataset; return p && "
                 f"Object.entries({json.dumps(expected)}).every(([key,value])=>p[key]===value);")
    return expected


def attack_viewer(browser, base, path):
    # These are deliberate CSP violations. Keep them after normal workflow
    # checks so the console can distinguish probes from application errors.
    origin = browser.js("return location.origin")
    browser.call("WebDriver:SwitchToFrame", {"id": 0})
    try:
        result = browser.async_js("""
            const [root, protectedPath, done] = arguments;
            let cookieDenied = false, parentDenied = false;
            try { void document.cookie; } catch { cookieDenied = true; }
            try { void parent.document; } catch { parentDenied = true; }
            const blocked = [];
            addEventListener('securitypolicyviolation', e => blocked.push(e.effectiveDirective));
            const wrongSender = new MessageChannel();
            let wrongSenderAnswered = false;
            wrongSender.port1.onmessage = () => { wrongSenderAnswered = true; };
            window.postMessage({type:'render', protocol:'dreamm-molecule/2'}, '*', [wrongSender.port2]);
            const protectedURL = root + protectedPath + '/structure/frame-00';
            const fetched = fetch(protectedURL, {credentials:'include'}).then(() => true, () => false);
            const script = document.createElement('script'); script.src = protectedURL; document.head.append(script);
            setTimeout(async () => done({cookieDenied, parentDenied, wrongSenderAnswered, fetched:await fetched,
                blocked, opaque:self.origin==='null'}), 400);
        """, origin, path)
        assert result["opaque"] and result["cookieDenied"] and result["parentDenied"], result
        assert not result["wrongSenderAnswered"] and not result["fetched"], result
        assert {"connect-src", "script-src-elem"} <= set(result["blocked"]), result
    finally:
        browser.call("WebDriver:SwitchToFrame", {"id": None})
    result = browser.async_js("""
        const done = arguments[arguments.length - 1], element = document.querySelector('[data-webgl]'), frame = element.contentWindow;
        const channel = new URL(element.src).searchParams.get('channel');
        const make = (change) => Object.assign({
            type:'render',protocol:'dreamm-molecule/2',channel,request:'a'.repeat(32),sequence:100,frame:'frame-49',
            sha256:'b'.repeat(64),bytes:new ArrayBuffer(1),expected:[1],atomic:false,
            sets:{reference:[1],pocket:[],interface:[]},surface:false,selection:[],reset:false,
        },change);
        async function send(data) {
            return await new Promise(resolve=>{
                const c=new MessageChannel(), timer=setTimeout(()=>{c.port1.close();resolve('timeout');},3000);
                c.port1.onmessage=e=>{clearTimeout(timer);c.port1.close();resolve(e.data?.status);};
                frame.postMessage(data,'*',[c.port2]);
            });
        }
        (async()=>{
            const replies=await Promise.all([
                send(make({frame:'frame-99'})), send(make({sets:{reference:[2],pocket:[],interface:[]}})),
                send(make({bytes:new ArrayBuffer(10000001)})), send(make({url:'/jobs/private'})),
                send(make({sequence:0})), send(make({expected:new Array(1),sets:{reference:[],pocket:[],interface:[]}})),
            ]);
            replies.push(await send(make({})));
            done(replies);
        })();
    """)
    assert result == ["rejected"] * 7, result
    print("Renderer security: seven rejected payloads; unexpected sender ignored; opaque origin, cookie and parent isolation verified; CSP blocked protected fetch and script loads", flush=True)


def install_cookie(browser, client, base):
    browser.visit(base + "/")
    for handler in client.http.handlers:
        if hasattr(handler, "cookiejar"):
            for cookie in handler.cookiejar:
                browser.call("WebDriver:AddCookie", {"cookie": {
                    "name": cookie.name, "value": cookie.value, "path": "/", "httpOnly": True}})


def run(browser, base, root, output, fallback=False):
    client = Client(base)
    # This retained suite exercises the original Modern layout selectors.
    # Both presentations share its viewer and backend; see test_presentations.py.
    assert client.call('/?ui=modern')[0] == 200

    def example(mode, name=""):
        data = client.form(mode, "/example")
        status, headers, _ = client.call("/example", data | ({"sample": name} if name else {}))
        assert status == 303
        return headers["Location"]

    first = example("M1")
    if fallback:
        install_cookie(browser, client, base)
        browser.visit(base + first + "/results?ui=modern")
        browser.wait("return document.querySelector('[data-molecular]')?.dataset.viewerState === 'fallback'")
        assert browser.js("return document.querySelector('[data-fallback] svg').childNodes.length") > 100
        assert browser.js("return !!document.querySelector('[data-frame-download]').href")
        browser.screenshot(output / "non-webgl-reference.png")
        print("Firefox WebGL-disabled profile: verified C-alpha fallback with protected frame export passed", flush=True)
        return
    nmr = example("M3")
    generated = example("M5", "1RLW")
    large = example("M5", "3RUK")
    af = example("M5", "O95425-2")
    statuses = {}
    for state in ("queued", "running", "failed"):
        code, headers, _ = client.call("/submit", client.form() | {"structure_id": "1RLW"})
        assert code == 303
        statuses[state] = headers["Location"]
        with closing(sqlite3.connect(root / "preview.sqlite")) as db, db:
            db.execute("UPDATE preview SET state=? WHERE id=?", (state, statuses[state].split("/")[-1]))
    statuses["completed"] = first

    install_cookie(browser, client, base)

    for label, width, height in (("desktop", 1440, 1080), ("mobile", 430, 1100)):
        browser.call("WebDriver:SetWindowRect", {"width": width, "height": height, "x": 0, "y": 0})
        for mode in range(1, 6):
            browser.visit(f"{base}/?ui=modern&mode=M{mode}" + ("#workflow" if mode > 1 else ""))
            browser.wait(f"return document.querySelector('input[name=mode]')?.value === 'M{mode}'")
            assert browser.js("return document.documentElement.scrollWidth <= window.innerWidth + 1")
            browser.screenshot(output / f"{label}-m{mode}.png", full=mode == 1)
        for state, path in statuses.items():
            browser.visit(base + path + '?ui=modern')
            expected = "succeeded" if state == "completed" else state
            browser.wait(f"return document.querySelector('[data-state]')?.textContent.trim().toLowerCase() === '{expected}'")
            if state == "completed":
                assert browser.js("return document.querySelector('[data-stage]').textContent") == "Results published"
            browser.screenshot(output / f"{label}-{state}.png")
        browser.visit(base + "/unknown-route?ui=modern")
        browser.wait("return document.querySelector('h1')?.textContent.includes('Request unavailable')")
        browser.screenshot(output / f"{label}-error.png")

        for case, path in (("reference", first), ("ensemble", nmr), ("generated", generated), ("3ruk", large), ("af", af)):
            receipt_code, _, raw = client.call(path + "/viewer-map")
            assert receipt_code == 200
            evidence = json.loads(raw)
            browser.visit(base + path + "/results?ui=modern")
            state = browser.wait("return ['molstar','fallback','unavailable'].includes(document.querySelector('[data-molecular]')?.dataset.viewerState) && document.querySelector('[data-molecular]').dataset.viewerState")
            if state != "molstar":
                browser.screenshot(output / f"{label}-{case}-unexpected.png")
            assert state == "molstar", (case, state, browser.js("return !!document.createElement('canvas').getContext('webgl2')"))
            viewer_state(browser, evidence, "frame-00")
            if case == "reference":
                assert len(evidence["frames"][0]["membrane"]) == 7
                browser.js("document.querySelector('[data-representation]').click()")
                browser.wait("return document.querySelector('[data-molecular]').dataset.renderedStyle==='atomic' && document.querySelector('[data-molecular]').dataset.viewerState==='molstar'")
            else:
                # Exercise the ranked result table, not just the matching chooser.
                browser.js("document.querySelector('.data-card [data-select-site]').click()")
                expected = {"ensemble": "frame-00", "generated": "frame-02", "3ruk": "frame-00", "af": "frame-01"}[case]
                assert int(viewer_state(browser, evidence, expected, evidence["sites"][0])["interfaceAtoms"]) > 0
                details = browser.js("return document.querySelector('[data-pocket-detail]').textContent")
                assert "Site 1" in details
                if case == "af":
                    assert "29.59" in browser.js("return document.querySelector('[data-quality]').textContent")
                    assert "4/16 frames" in details and "A 34" in details
            assert browser.js("return document.documentElement.scrollWidth <= window.innerWidth + 1")
            browser.js("window.scrollTo(0,0)")
            browser.screenshot(output / f"{label}-{case}.png")
            if case in {"ensemble", "af"}:
                browser.js("""const f=document.querySelector('[data-frame]'); f.value='frame-03';
                    f.dispatchEvent(new Event('change'));""")
                selection = viewer_state(browser, evidence, "frame-03", evidence["sites"][0])
                if case == "af":
                    assert "absent in this frame" in browser.js("return document.querySelector('[data-pocket-detail]').textContent")
                    assert selection["interfaceAtoms"] == selection["pocketAtoms"] == "0"
        viewport = browser.js("return window.innerWidth")
        print(f"{label} ({viewport}px): five forms, four job states, error, five rendered 3D fixtures and frame navigation passed", flush=True)

    browser.js("document.querySelector('#exports').scrollIntoView()")
    assert browser.js("return [...document.querySelectorAll('.export-list a')].some(a=>a.href.endsWith('/files/membrane'))")
    browser.screenshot(output / "mobile-downloads.png")
    messages = (output / "firefox.log").read_text(errors="replace").splitlines()
    unexpected = [line for line in messages if any(token in line.lower() for token in
                  ("content-security-policy", "blocked by csp", "dreamm molecule renderer:", "javascript error: http://127."))]
    assert not unexpected, unexpected
    print("Firefox normal workflows: no application console errors or CSP violations", flush=True)
    browser.visit(base + first + "/results?ui=modern")
    browser.wait("return document.querySelector('[data-molecular]')?.dataset.viewerState==='molstar'")
    attack_viewer(browser, base, first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("php", type=Path)
    parser.add_argument("firefox", type=Path)
    parser.add_argument("--fallback", action="store_true")
    args = parser.parse_args()
    parent = WEB / ".local"
    output = parent / "browser-check"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix="marionette-") as tmp:
        root = Path(tmp)
        browser_port = port()
        profile = root / "profile"
        profile.mkdir()
        (profile / "user.js").write_text(
            f'user_pref("marionette.port", {browser_port});\n'
            f'user_pref("webgl.disabled", {str(args.fallback).lower()});\n'
            f'user_pref("webgl.force-enabled", {str(not args.fallback).lower()});\n'
            'user_pref("gfx.webrender.software", true);\n'
            'user_pref("browser.startup.page", 0);\nuser_pref("browser.shell.checkDefaultBrowser", false);\n',
            encoding="ascii")
        name = "firefox-fallback.log" if args.fallback else "firefox.log"
        with preview(args.php.resolve(), root / "data") as base, (output / name).open("wb") as log:
            child = subprocess.Popen([str(args.firefox.resolve()), "-no-remote", "-headless", "-profile", str(profile), "--marionette"],
                                     env={**os.environ, "MOZ_HEADLESS": "1"}, stdout=log, stderr=log)
            try:
                deadline = time.monotonic() + 25
                while time.monotonic() < deadline:
                    try:
                        connection = socket.create_connection(("127.0.0.1", browser_port), timeout=45)
                        break
                    except ConnectionRefusedError:
                        time.sleep(.3)
                else:
                    raise RuntimeError("Firefox Marionette did not start")
                with connection:
                    browser = Browser(connection)
                    run(browser, base, root / "data", output, args.fallback)
                    browser.call("Marionette:Quit", {"flags": ["eForceQuit"]})
            finally:
                if child.poll() is None:
                    child.terminate()
                child.wait(timeout=10)
