"""Stage only allowlisted, hash-checked public-fixture result bytes outside webroot."""
import argparse
from contextlib import closing
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys
from viewer_evidence import ensemble_scene, reference_scene

WEB = Path(__file__).resolve().parents[1]
REPO = WEB.parents[1]
sys.path.insert(0, str(REPO / "prototype/m1"))
from dreamm_m1.pdb_input import read_pdb_source


def ensemble_reference(read, name):
    """Reproduce the retained M5 source-PDB UID namespace, separate from M1."""
    raw = read(name)
    provenance = json.loads(read("exports/reference-conservation.json"))
    source = read_pdb_source(raw, expected_sha256=provenance["source_sha256"])
    return {"residues": [
        {"python_locator": vars(atom.locator), "residue_uid": atom.residue.uid,
         "processed_resname": atom.residue.source_resname}
        for atom in source.reference_atoms if atom.atom_name_raw.strip() == "CA"
    ]}


def read_case(group, case):
    evidence = REPO / "assessment" / group
    manifest = {row["path"]: row for row in json.loads((evidence / f"{case}-files.json").read_bytes())}

    def read(name):
        key = f"{case}/{name}"
        record = manifest[key]
        raw = (evidence / "results" / key).read_bytes()
        if len(raw) != record["bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError(f"Retained artifact failed verification: {key}")
        return raw

    return read


def stage(root):
    root.mkdir(parents=True, exist_ok=True)
    if WEB.joinpath("public").resolve() in (root.resolve(), *root.resolve().parents):
        raise ValueError("Fixture and session data must be outside public")
    for path in ("sessions", "uploads", "fixtures"):
        (root / path).mkdir(exist_ok=True)
    with closing(sqlite3.connect(root / "preview.sqlite")) as db:
        db.executescript((WEB / "config/preview.sql").read_text(encoding="ascii"))

    def publish(case, summary):
        directory = root / "fixtures" / case
        directory.mkdir(exist_ok=True)
        files = {}

        def add(key, name, role, label, raw):
            (directory / name).write_bytes(raw)
            files[key] = {"name": name, "role": role, "label": label, "bytes": len(raw),
                          "sha256": hashlib.sha256(raw).hexdigest()}

        def finish():
            (directory / "manifest.json").write_text(json.dumps({
                "schema": "dreamm-web-result/1", "summary": summary, "artifacts": files,
            }, indent=2), encoding="utf-8")

        return add, finish

    read = read_case("m1-native-20261107", "m1-1rlw-r3")
    add, finish = publish("reference", {"description": "Frozen 1RLW reference prediction.", "frames": 1,
        "reference_outcome": "Positive · 7 retained calls", "ensemble_outcome": "Not requested",
        "method": "Original DREAMM classifier"})
    frame = read("native/extraction/prepared.pdb")
    membrane = read("native/prediction/membrane.csv")
    add("frame-00", "1RLW-prepared.pdb", "structure", "Reference model 0", frame)
    add("membrane", "membrane.csv", "membrane", "Membrane residue predictions", membrane)
    scene = reference_scene(frame, json.loads(read("native/extraction/adapter_map.json")), membrane)
    add("viewer-map", "viewer-map.json", "viewer-map", "Verified frame and selection map",
        json.dumps(scene, separators=(",", ":")).encode())
    finish()

    for name, group, case, structure, reference_group, reference_case, archive in (
        ("ensemble", "m1-scaling-20261107", "m34-2ks4-sites", "2KS4", "m1-scaling-20261107", "m1-2ks4-reference", "2KS4-DREAMM-P2Rank-2.5.1.zip"),
        ("generated", "m5-1rlw-pca-v1", "m5-1rlw-sites-v6", "1RLW", "m1-native-20261107", "m1-1rlw-r3", "1RLW-M5-P2Rank-2.5.1.zip"),
        ("generated-3ruk", "m5-scaling-20261109", "m5-3ruk-essa-resume", "3RUK", "m1-scaling-20261107", "m1-3ruk-full", None),
        ("generated-af", "m5-scaling-20261109", "m5-o95425-2-essa", "O95425-2", "m1-scaling-20261107", "m1-o95425-resume", None),
    ):
        read = read_case(group, case)
        profile_raw = read("exports/default/profile-result.json")
        profile = json.loads(profile_raw)
        count = len(profile["frames"])
        af = name == "generated-af"
        quality = {"label": "A34 · pLDDT 29.59 (low structural confidence)", "site": "site-1"} if af else None
        warnings = ["For this large frozen fixture, the ZIP was not present in the retained local evidence."] if archive is None else []
        add, finish = publish(name, {"description": f"Frozen {structure} ensemble using the default pocket profile.",
            "frames": count, "reference_outcome": "Positive", "ensemble_outcome": profile["status"],
            "method": "P2Rank 2.5.1 · default", "quality": quality["label"] if quality else None, "warnings": warnings})
        frame_data = []
        for index, row in enumerate(profile["frames"]):
            filename = row["name"]
            predictor = read("exports/default/visualizations/data/" + filename)
            prediction = read("exports/default/" + filename + "_predictions.csv")
            frame_data.append((filename, predictor, prediction))
            add(f"frame-{index:02}", filename, "structure",
                "Reference · frame 0" if index == 0 else f"Analysis frame {index}", predictor)
            add(f"predictions-{index:02}", f"predictions-{index:02}.csv", "export",
                f"Frame {index} · raw P2Rank predictions", prediction)
            add(f"residues-{index:02}", f"residues-{index:02}.csv", "export",
                f"Frame {index} · raw P2Rank residue predictions",
                read("exports/default/" + filename + "_residues.csv"))
        membrane = read("exports/reference-membrane.csv")
        add("membrane", "reference-membrane.csv", "membrane", "Reference membrane residues", membrane)
        if name == "ensemble":
            reference = read_case(reference_group, reference_case)
            adapter = json.loads(reference("native/extraction/adapter_map.json"))
        else:
            adapter = ensemble_reference(read, "reference.pdb" if af else "exports/source-model-0.pdb")
        mapping = json.loads(read("prepared-frames.json" if af else "exports/frame-residue-mapping.json"))
        scene = ensemble_scene(frame_data, profile, adapter, membrane, mapping, direct_projection=af, quality=quality)
        # Preserve the scientific number tokens for the UI, including precision
        # beyond the browser's floating-point representation.
        precise = json.loads(profile_raw, parse_float=str)
        for display, original in zip(scene["sites"], precise["sites"], strict=True):
            for key, role in (("score", "highest_score"), ("essa", "ESSA_mean"), ("conservation", "conservation_mean")):
                display[key] = str(original[role])
        add("viewer-map", "viewer-map.json", "viewer-map", "Verified frame and selection map",
            json.dumps(scene, separators=(",", ":")).encode())
        for key, name_on_disk, role, title in [
            ("pockets", "interface-pockets.csv", "pockets", "Interface pockets by frame"),
            ("sites", "binding-sites.csv", "sites", "Ranked interface sites"),
            ("sites-xlsx", "binding-sites.xlsx", "export", "Ranked interface sites spreadsheet"),
            ("pockets-xlsx", "interface-pockets.xlsx", "export", "Interface pocket spreadsheet"),
            ("summary", "results.txt", "export", "Scientific summary"),
        ]:
            add(key, name_on_disk, role, title, read("exports/default/" + name_on_disk))
        if af:
            score_frames = []
            for index in range(count):
                filename = f"frame-{index:02}.json"
                raw = read("exports/essa-frame-scores/" + filename)
                add(f"essa-raw-{index:02}", "essa-" + filename, "export", f"Frame {index} · exact ESSA evidence", raw)
                score_frames.append(json.loads(raw, parse_float=str))
        else:
            scores = read("exports/essa-frame-residue-scores.json")
            add("essa-raw", "essa-frame-residue-scores.json", "export", "Exact ESSA score evidence", scores)
            score_frames = json.loads(scores, parse_float=str)["frames"]
        table = io.StringIO()
        writer = csv.writer(table, lineterminator="\n")
        writer.writerow(["frame_index", "frame_sha256", "residue_key", "ESSA_score", "availability"])
        for frame in score_frames:
            if frame["scores"] is None:
                writer.writerow([frame["index"], frame.get("frame_sha256", ""), "", "",
                                 frame.get("status", "unavailable")])
                continue
            writer.writerows((frame.get("index", frame.get("frame")), frame.get("frame_sha256", frame.get("sha256", "")),
                              key, score, frame.get("status", "recorded"))
                             for key, score in frame["scores"].items())
        add("essa", "essa-frame-scores.csv", "essa", "ESSA metrics by frame", table.getvalue().encode())
        pml = "exports/default/visualizations/" + profile["frames"][0]["name"] + ".pml"
        pml_label = "PyMOL script (support files in ZIP)" if archive else "PyMOL script (download companion frame separately)"
        add("pml", Path(pml).name, "export", pml_label, read(pml))
        if archive:
            add("archive", archive, "export", "Complete result package", read(archive))
        finish()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    stage(parser.parse_args().root.absolute())
