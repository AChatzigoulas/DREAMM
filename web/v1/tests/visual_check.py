"""Take real Firefox screenshots of the local PHP preview at two widths."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from http_test import preview, WEB


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("php", type=Path)
parser.add_argument("firefox", type=Path)
args = parser.parse_args()

parent = WEB / ".local"
parent.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=parent, prefix="browser-") as tmp:
    scratch = Path(tmp)
    with preview(args.php.resolve(), scratch / "data") as base:
        for label, size in (("desktop", "1440,1340"), ("mobile", "390,1550")):
            profile = scratch / label
            profile.mkdir()
            target = parent / ("preview-" + label + ".png")
            env = {**os.environ, "MOZ_HEADLESS": "1"}
            subprocess.run([str(args.firefox.resolve()), "-no-remote", "-profile", str(profile),
                            "-headless", "--window-size", size, "--screenshot", str(target), base + "/"],
                           env=env, timeout=30, check=True)
            if target.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                raise ValueError("Screenshot is unavailable")
            print(target)
