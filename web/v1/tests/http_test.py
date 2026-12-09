"""Exercise the PHP vertical slice over loopback without any scientific worker."""
import argparse
from contextlib import closing, contextmanager
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import tempfile
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from html import unescape
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener

from stage_preview import WEB, stage


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class Client:
    def __init__(self, base):
        self.base = base
        self.http = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()), NoRedirect())

    def call(self, path, post=None, files=None):
        if getattr(self, 'ui', None) and not re.search(r'(?:[?&])ui(?:=|\[)', path):
            path += ('&' if '?' in path else '?') + 'ui=' + self.ui
        headers = {}
        data = None
        if files:
            boundary = "dreamm-fixture-upload"
            data = b""
            for name, value in post.items():
                data += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
            for name, value in files.items():
                filename, content = value if isinstance(value, tuple) else ('fixture.pdb', value)
                data += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"'
                         '\r\nContent-Type: application/octet-stream\r\n\r\n').encode() + content + b"\r\n"
            data += f"--{boundary}--\r\n".encode()
            headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
        elif post is not None:
            data = urlencode(post).encode()
        try:
            reply = self.http.open(Request(self.base + path, data=data, headers=headers), timeout=120 if files else 5)
        except HTTPError as error:
            reply = error
        with reply:
            return reply.code, reply.headers, reply.read()

    def form(self, mode="M1", action="/submit"):
        code, _, page = self.call("/?mode=" + mode)
        assert code == 200, (code, page[:120])
        sections = re.findall(rb'<form\b[^>]*>.*?</form>', page, re.S)
        section = next(part for part in sections if urlsplit(unescape(re.search(rb'action="([^"]+)"',part)[1].decode())).path == action
                       and f'data-mode="{mode}"'.encode() in part)
        fields = {name.decode(): value.decode() for name, value in
                  re.findall(rb'type="hidden" name="([a-z]+)" value="([a-zA-Z0-9]+)"', section)}
        return fields


@contextmanager
def preview(php, root, port=0):
    stage(root)
    if port == 0:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    settings = ["-n"]
    if os.name == "nt":
        settings += ["-d", f"extension_dir={Path(php).parent / 'ext'}", "-d", "extension=pdo_sqlite"]
    settings += ["-d", "upload_max_filesize=100000000", "-d", "post_max_size=101048576", "-d", "memory_limit=256M", "-d", f"upload_tmp_dir={root / 'uploads'}"]
    env = {**os.environ, "DREAMM_PREVIEW": "1", "DREAMM_WEB_DATA": str(root)}
    with (root / "server.log").open("wb") as log:
        child = subprocess.Popen([str(php), *settings, "-S", f"127.0.0.1:{port}", "-t", str(WEB / "public"),
                                  str(WEB / "public/index.php")], cwd=WEB, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and child.poll() is None:
                try:
                    if Client(base).call("/")[0] == 200:
                        break
                except (URLError, TimeoutError):
                    pass
                time.sleep(.1)
            else:
                log.flush()
                raise RuntimeError((root / "server.log").read_text(errors="replace"))
            yield base
        finally:
            child.terminate()
            child.wait(timeout=10)


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.client = Client(self.base)

    def submitted(self, path, fields, files=None):
        code, headers, body = self.client.call(path, fields, files)
        self.assertEqual(code, 303, body[:500])
        return urlsplit(headers["Location"]).path

    def job(self, path):
        code, headers, raw = self.client.call(path + "/status")
        self.assertEqual(code, 200)
        self.assertIn("no-store", headers["Cache-Control"])
        return json.loads(raw)

    def test_submission_and_refresh_for_all_modes(self):
        first = (self.root / "fixtures/reference/1RLW-prepared.pdb").read_bytes()
        atoms = b"".join(line for line in first.splitlines(keepends=True) if line.startswith(b"ATOM  "))
        multi = b"MODEL        4\n" + atoms + b"ENDMDL\nMODEL        8\n" + atoms + b"ENDMDL\n"
        cases = [("M1", {"structure_id": "1rlw", "chains": "A, A B"}, None),
                 ("M2", {}, {"structure": multi}), ("M3", {"structure_id": "2KS4", "chains": ""}, None),
                 ("M4", {}, {"structure": first}), ("M4", {}, {"structure": multi}),
                 ("M5", {"structure_id": "1RLW", "n_additional": "1"}, None),
                 ("M5", {"structure_id": "1RLW", "n_additional": "50"}, None)]
        for mode, extra, uploads in cases:
            with self.subTest(mode=mode, extra=extra):
                fields = self.client.form(mode) | extra
                path = self.submitted("/submit", fields, uploads)
                self.assertEqual(self.submitted("/submit", fields, uploads), path)
                self.assertEqual(self.job(path)["state"], "queued")
                self.assertIsNone(self.job(path)["queue_position"])
                with closing(sqlite3.connect(self.root / "preview.sqlite")) as db:
                    spec = json.loads(db.execute("SELECT spec FROM preview WHERE id=?", (path.split("/")[-1],)).fetchone()[0])
                if uploads:
                    self.assertEqual(spec["source_model_count"], 2 if uploads["structure"] == multi else 1)
                    self.assertEqual((self.root / "uploads" / (spec["upload_id"] + ".pdb")).read_bytes(), uploads["structure"])
                if mode == "M1":
                    self.assertEqual(spec["auth_chains"], ["A", "B"])

    def test_all_five_fixture_results_and_attachment_bytes(self):
        for mode in ("M1", "M2", "M3", "M4", "M5"):
            with self.subTest(mode=mode):
                path = self.submitted("/example", self.client.form(mode, "/example"))
                self.assertEqual(self.job(path)["state"], "succeeded")
                self.assertTrue(self.job(path)["results_ready"])
                code, headers, raw = self.client.call(path + "/results")
                self.assertEqual(code, 200, raw[:500])
                self.assertIn(b"Membrane", raw)
                self.assertIn("script-src 'self'", headers["Content-Security-Policy"])
                case = {"M1": "reference", "M2": "reference", "M3": "ensemble", "M4": "ensemble", "M5": "generated"}[mode]
                folder = self.root / "fixtures" / case
                items = json.loads((folder / "manifest.json").read_bytes())["artifacts"]
                self.assertEqual(raw.count(b"<option value="), {"reference": 1, "ensemble": 20, "generated": 3}[case])
                for key in (["membrane", "frame-00"] if case == "reference" else
                            ["membrane", "pml", "sites-xlsx", "archive", "essa"]):
                    status, head, result = self.client.call(path + "/files/" + key)
                    self.assertEqual(status, 200)
                    self.assertIn("attachment", head["Content-Disposition"])
                    self.assertEqual(result, (folder / items[key]["name"]).read_bytes())

    def test_access_recovery_and_legacy_urls(self):
        path = self.submitted("/example", self.client.form(action="/example"))
        status, headers, body = self.client.call(path)
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", headers.get("Set-Cookie", "HttpOnly"))
        key = re.search(rb"<code>([a-f0-9.]+)</code>", body)[1].decode()
        other = Client(self.base)
        for url in [path, path + "/status", path + "/results", path + "/files/membrane", path + "/structure/frame-00"]:
            self.assertEqual(other.call(url)[0], 404)
        code, _, page = other.call("/recover")
        self.assertEqual(code, 200)
        csrf = re.search(rb'name="csrf" value="([a-f0-9]+)"', page)[1].decode()
        code, header, _ = other.call("/recover", {"key": key, "csrf": csrf})
        self.assertEqual((code, header["Location"]), (303, path))
        self.assertEqual(other.call(path + "/files/membrane")[0], 200)
        self.assertEqual(other.call("/waiting2.php?job=" + path.split("/")[-1])[1]["Location"], path)
        self.assertEqual(other.call("/downloads2.php?pdb_code=1RLW&outpt=old")[0], 410)

    def test_invalid_inputs_and_paths_are_rejected(self):
        fields = self.client.form()
        for body in [fields | {"structure_id": "1RLW", "csrf": "bad"},
                     fields | {"structure_id": "https://private"},
                     fields | {"structure_id": "1RLW", "chains": "A;command"},
                     fields | {"structure_id": "1RLW", "command": "anything"}]:
            self.assertIn(self.client.call("/submit", body)[0], [403, 422])
        mode5 = self.client.form("M5")
        for count in ("0", "51", "2.5"):
            self.assertEqual(self.client.call("/submit", mode5 | {"structure_id": "1RLW", "n_additional": count})[0], 422)
        fields = self.client.form("M4")
        for invalid in (b"data_1RLW\nloop_\n_atom_site.id\n", b"MODEL        1\nENDMDL\n", b"ATOM  X\x00"):
            self.assertEqual(self.client.call("/submit", fields, {"structure": invalid})[0], 422)
        for url in ("/app/Queue.php", "/fixtures/reference/manifest.json", "/%2e%2e/app/Queue.php"):
            self.assertEqual(self.client.call(url)[0], 404)

    def test_conflicting_retry_and_legacy_post_adapter(self):
        fields = self.client.form()
        base = {key: fields[key] for key in ("csrf", "nonce")}
        path = self.submitted("/upload.php", base | {"pdb_code": "1rlw", "chains": "A"})
        self.assertEqual(self.job(path)["mode"], "M1")
        self.assertEqual(self.client.call("/upload.php", base | {"pdb_code": "2ks4", "chains": "A"})[0], 409)

    def test_manifest_hash_blocks_modified_bytes(self):
        path = self.submitted("/example", self.client.form(action="/example"))
        target = self.root / "fixtures/reference/membrane.csv"
        original = target.read_bytes()
        try:
            target.write_bytes(b"!" + original[1:])
            self.assertEqual(self.client.call(path + "/files/membrane")[0], 404)
        finally:
            target.write_bytes(original)

    def test_status_follows_persisted_lifecycle_without_publishing_failed_jobs(self):
        path = self.submitted("/submit", self.client.form() | {"structure_id": "1RLW"})
        self.assertEqual(self.job(path)["state"], "queued")
        for state in ("running", "failed"):
            with closing(sqlite3.connect(self.root / "preview.sqlite")) as db, db:
                db.execute("UPDATE preview SET state=? WHERE id=?", (state, path.split("/")[-1]))
            self.assertEqual(self.job(path)["state"], state)
            self.assertFalse(self.job(path)["results_ready"])
            self.assertEqual(self.client.call(path + "/results")[0], 404)

    def test_missing_publication_never_authorizes_a_completion_redirect(self):
        path = self.submitted('/example', self.client.form(action='/example'))
        target = self.root/'fixtures/reference/manifest.json'
        original = target.read_bytes()
        try:
            target.unlink()
            self.assertFalse(self.job(path)['results_ready'])
            target.write_bytes(b'{not-json')
            self.assertFalse(self.job(path)['results_ready'])
        finally:
            target.write_bytes(original)
        member = self.root/'fixtures/reference/membrane.csv'
        backup = member.with_suffix('.save')
        member.rename(backup)
        try:self.assertFalse(self.job(path)['results_ready'])
        finally:backup.replace(member)
        self.assertTrue(self.job(path)['results_ready'])

    def test_exact_100_mb_uploads_queue_without_scientific_execution(self):
        fixtures = [('M2','pdb',(self.root/'fixtures/reference/1RLW-prepared.pdb').read_bytes()),
                    ('M4','cif',b'data_boundary\nloop_\n_atom_site.id\n1\n')]
        for mode,extension,prefix in fixtures:
            marker = b'REMARK ' if extension=='pdb' else b'# '
            size=100000000-len(prefix);count,tail=divmod(size,80)
            if tail and tail<len(marker)+1:count-=1;tail+=80
            data=prefix+(marker+b' '*(79-len(marker))+b'\n')*count
            if tail:data+=marker+b' '*(tail-len(marker)-1)+b'\n'
            self.assertEqual(len(data),100000000)
            fields=self.client.form(mode)
            path=self.submitted('/submit',fields,{'structure':('boundary.'+extension,data)})
            self.assertEqual(self.job(path)['state'],'queued')
            self.assertFalse(self.job(path)['results_ready'])
            self.assertEqual(self.client.call('/submit',self.client.form(mode),
                {'structure':('boundary.'+extension,data+b' ')})[0],422)
            del data

    def test_long_running_job_has_elapsed_but_no_invented_position_or_eta(self):
        path = self.submitted("/submit", self.client.form() | {"structure_id": "1RLW"})
        with closing(sqlite3.connect(self.root / "preview.sqlite")) as db, db:
            db.execute("UPDATE preview SET state='running', created=created-86400 WHERE id=?", (path.split("/")[-1],))
        state = self.job(path)
        self.assertGreaterEqual(state["elapsed_seconds"], 86400)
        self.assertIsNone(state["queue_position"])
        self.assertNotIn("percentage", state)
        self.assertNotIn("eta", state)

    def test_large_verified_frames_and_viewer_map_are_capability_bound(self):
        path = self.submitted("/example", self.client.form("M5", "/example") | {"sample": "O95425-2"})
        code, headers, raw = self.client.call(path + "/viewer-map")
        self.assertEqual(code, 200)
        self.assertIn("application/json", headers["Content-Type"])
        result = json.loads(raw)
        self.assertEqual(len(result["frames"]), 16)
        site = result["sites"][0]
        self.assertEqual((site["frames"], site["denominator"]), (4, 16))
        self.assertEqual([x["frame"] for x in site["members"]], [1, 5, 12, 14])
        target = path + "/structure/frame-01"
        self.assertEqual(Client(self.base).call(target)[0], 404)
        self.assertEqual(Client(self.base).call(path + "/viewer-map")[0], 404)
        code, headers, raw = self.client.call(target)
        self.assertEqual(code, 200)
        self.assertGreater(len(raw), 2_000_000)
        self.assertIn("inline", headers["Content-Disposition"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.client.call(path + "/structure/pml")[0], 404)

    def test_model_bound_and_malicious_upload_are_rejected(self):
        first = (self.root / "fixtures/reference/1RLW-prepared.pdb").read_bytes()
        atom = next(line for line in first.splitlines(keepends=True) if line.startswith(b"ATOM  "))
        too_many = b"".join(f"MODEL     {n:4}\n".encode() + atom + b"ENDMDL\n" for n in range(1, 52))
        fields = self.client.form("M2")
        for data in (b"<?php echo 'bad'; ?>", b"<script>alert(1)</script>", too_many, b"\x00" + atom):
            self.assertEqual(self.client.call("/submit", fields, {"structure": data})[0], 422)

    def test_removed_or_replaced_viewer_receipt_fails_closed(self):
        path = self.submitted("/example", self.client.form(action="/example"))
        target = self.root / "fixtures/reference/viewer-map.json"
        original = target.read_bytes()
        backup = target.with_suffix(".backup")
        target.rename(backup)
        try:
            self.assertEqual(self.client.call(path + "/viewer-map")[0], 404)
            target.write_bytes(original.replace(b'"frame-00"', b'"frame-01"', 1))
            self.assertEqual(self.client.call(path + "/viewer-map")[0], 404)
        finally:
            backup.replace(target)

    def test_renderer_csp_and_public_cors_are_scoped(self):
        path = self.submitted("/example", self.client.form(action="/example"))
        for url in ("/", path, path + "/results", path + "/viewer-map", path + "/structure/frame-00"):
            code, headers, _ = self.client.call(url)
            self.assertEqual(code, 200)
            self.assertNotIn("unsafe-eval", headers["Content-Security-Policy"])
            self.assertIsNone(headers.get("Access-Control-Allow-Origin"))
        _, headers, html = self.client.call(path + "/results")
        self.assertIn(b'sandbox="allow-scripts"', html)
        self.assertNotIn(b"allow-same-origin", html)
        self.assertIn("frame-src 'self'", headers["Content-Security-Policy"])
        code, headers, html = Client(self.base).call("/molecular-frame")
        self.assertEqual(code, 200)
        self.assertIsNone(headers.get("Set-Cookie"))
        csp = headers["Content-Security-Policy"]
        self.assertIn("sandbox allow-scripts", csp)
        self.assertIn("connect-src blob:", csp)
        self.assertIn("frame-ancestors 'self'", csp)
        self.assertIn("'unsafe-eval'", csp)
        self.assertNotIn("script-src 'self'", csp)
        self.assertEqual(html.count(b"crossorigin=\"anonymous\" integrity=\"sha384-"), 2)
        code, headers, _ = self.client.call("/assets/molstar-5.13.0/molstar.js")
        self.assertEqual(code, 200)
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("php", type=Path)
    args = parser.parse_args()
    parent = WEB / ".local"
    parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix="http-test-") as tmp:
        HttpTests.root = Path(tmp).absolute()
        with preview(args.php.resolve(), HttpTests.root) as HttpTests.base:
            result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(HttpTests))
    raise SystemExit(not result.wasSuccessful())
