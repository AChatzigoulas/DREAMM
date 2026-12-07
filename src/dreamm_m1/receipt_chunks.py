"""Source-bound, byte-preserving receipt chunks under the caller's work budget."""
import hashlib
import io
import os
from itertools import islice
from pathlib import Path

from .capture import LIMIT, _json, _parents, _read, _not_link
from .identity import canonical, digest, require, sha
from .local_budget import scratch_bytes


CHUNKABLE = frozenset(("charge-map.json", "preparation-map.json", "adapter_map.json",
                      "join.json", "unscaled.json", "scaling.json", "msms-surface.face", "msms-surface.vert"))
SCHEMA = "dreamm-scientific-receipt-chunks/1"


def _location(path):
    path = Path(path).absolute()
    require(path.name in CHUNKABLE and ".." not in path.parts,
            "ARTIFACT_MISSING_OR_MALFORMED", "unsupported receipt path or role")
    _parents(path.parent)
    return path, path.with_name(path.name + ".chunks")


def _write(path, raw):
    require(0 < len(raw) <= LIMIT, "RESOURCE_LIMIT", "physical receipt file exceeds bound")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
        stream.write(raw)


def _part(index):
    return f"part-{index:02d}.bin"


def write_scientific_receipt(path, raw, *, fixture_sha256):
    """Keep ordinary receipts byte-identical. Seal oversize receipts with an index."""
    path, folder = _location(path)
    sha(fixture_sha256)  # Historical field name; binds every input, not a fixture allowlist.
    require(isinstance(raw, bytes) and 0 < len(raw) <= scratch_bytes(), "RESOURCE_LIMIT", "receipt exceeds the admitted work budget")
    require(not os.path.lexists(path) and not os.path.lexists(folder),
            "ARTIFACT_MISSING_OR_MALFORMED", "receipt destination already exists")
    if len(raw) <= LIMIT:
        _write(path, raw)
        return path

    folder.mkdir(mode=0o700)
    parts = []
    view = memoryview(raw)
    for index, offset in enumerate(range(0, len(raw), LIMIT)):
        part = view[offset:offset + LIMIT]
        _write(folder / _part(index), part)
        parts.append(digest(part))
    manifest = canonical({"schema": SCHEMA, "fixture_sha256": fixture_sha256, "name": path.name,
                          "bytes": len(raw), "sha256": digest(raw), "parts": parts})
    _write(folder / ".manifest.pending", manifest)
    os.replace(folder / ".manifest.pending", folder / "manifest.json")
    for item in folder.iterdir():
        with item.open('rb') as stream:os.fsync(stream.fileno())
    fd=os.open(folder,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return folder / "manifest.json"


def iter_scientific_receipt(path, *, fixture_sha256):
    """Verify bounded parts in order; consumers must exhaust for whole-file validation."""
    sha(fixture_sha256)
    path, folder = _location(path)
    if not os.path.lexists(folder):
        # Older valid feature checkpoints can contain an unchunked logical
        # receipt. Stream those bytes without rewriting or imposing a new cap.
        before=_not_link(path)
        require(0<before.st_size<=scratch_bytes(),'RESOURCE_LIMIT','receipt exceeds admitted work budget')
        fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
        with os.fdopen(fd,'rb') as stream:
            opened=os.fstat(stream.fileno())
            require((opened.st_dev,opened.st_ino)==(before.st_dev,before.st_ino),
                    'ARTIFACT_MISSING_OR_MALFORMED','receipt replaced')
            length=0
            while True:
                data=stream.read(min(LIMIT,before.st_size-length+1))
                if not data:break
                length+=len(data)
                require(length<=before.st_size,'ARTIFACT_MISSING_OR_MALFORMED','receipt grew')
                yield data
            after=os.fstat(stream.fileno())
        require(length==before.st_size and (after.st_size,after.st_mtime_ns)==(before.st_size,before.st_mtime_ns),
                'ARTIFACT_MISSING_OR_MALFORMED','receipt changed during read')
        return
    require(not os.path.lexists(path),
            "ARTIFACT_MISSING_OR_MALFORMED", "conflicting receipt or foreign chunk fixture")
    _parents(folder)
    manifest = _json(_read(folder / "manifest.json", LIMIT))
    require(isinstance(manifest, dict) and set(manifest) == {"schema", "fixture_sha256", "name", "bytes", "sha256", "parts"}
            and manifest["schema"] == SCHEMA and manifest["fixture_sha256"] == fixture_sha256
            and manifest["name"] == path.name and type(manifest["bytes"]) is int and LIMIT < manifest["bytes"] <= scratch_bytes(),
            "ARTIFACT_MISSING_OR_MALFORMED", "chunk manifest identity or size")
    total = manifest["bytes"]
    count = (total + LIMIT - 1) // LIMIT
    parts = manifest["parts"]
    require(isinstance(parts, list) and len(parts) == count
            and set(entry.name for entry in islice(folder.iterdir(), count + 2)) == {"manifest.json", *(_part(i) for i in range(count))},
            "ARTIFACT_MISSING_OR_MALFORMED", "chunk count or file set")
    sha(manifest['sha256'])
    whole=hashlib.sha256();length=0
    for index, expected in enumerate(parts):
        sha(expected)
        data = _read(folder / _part(index),LIMIT)
        require(len(data) == min(LIMIT, total - length) and digest(data) == expected,
                "ARTIFACT_MISSING_OR_MALFORMED", "chunk length or hash")
        length+=len(data);whole.update(data)
        yield data
    require(length == total and whole.hexdigest() == manifest["sha256"],
            "ARTIFACT_MISSING_OR_MALFORMED", "whole receipt length or hash")


def read_scientific_receipt(path, *, fixture_sha256):
    """Materialize only when an existing JSON consumer needs bytes; no second full copy."""
    with io.BytesIO() as output:
        for data in iter_scientific_receipt(path,fixture_sha256=fixture_sha256):output.write(data)
        return output.getvalue()
