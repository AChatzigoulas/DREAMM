"""Translate retained identities to a browser-only view. Never infer a pocket by proximity."""
from collections import defaultdict
import csv
import hashlib
import io
import json
import math


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rows(raw):
    return [{key.strip(): val.strip() for key, val in row.items()}
            for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))]


def pdb_atoms(raw):
    """Keep the actual serial and full identity in one bound, single-model PDB."""
    atoms, groups, lines = {}, defaultdict(list), {}
    models = 0
    for number, line in enumerate(raw.decode("ascii").splitlines(), 1):
        if line.startswith("MODEL "):
            models += 1
        if not line.startswith(("ATOM  ", "HETATM")):
            continue
        serial = int(line[6:11])
        key = line[21:22].strip(), line[22:26].strip(), line[26:27].strip()
        require(0 < serial <= 99999 and serial not in atoms, "Ambiguous PDB atom serial")
        require(all(math.isfinite(float(line[start:start+8])) for start in (30, 38, 46)), "Invalid coordinates")
        atoms[serial] = (key, line[17:20].strip(), line[12:16].strip(), line[16:17].strip())
        if line.startswith("ATOM  "):
            groups[key].append(serial)
        lines[number] = serial
    require(models <= 1 and atoms, "Expected exactly one published frame")
    return atoms, groups, lines


def reference_rows(adapter, membrane):
    source = {}
    for row in adapter["residues"]:
        loc = row["python_locator"]
        key = loc["chain"].strip(), loc["resnum"], loc["insertion"].strip()
        require(key not in source, "Ambiguous chain/residue/insertion locator")
        source[key] = row
    called = {}
    for row in rows(membrane):
        key = row["chain"], row["resnum"], row.get("insertion_code", "")
        require(key in source, "Membrane residue is not in the reference receipt")
        receipt = source[key]
        uid = receipt["residue_uid"]
        require(uid not in called, "Duplicate membrane call")
        called[uid] = {"uid": uid, "chain": key[0], "residue": key[1], "insertion": key[2],
                       "amino_acid": row["Amino acid"], "terminal_flag": row["broken_chain"]}
    return source, called


def reference_scene(frame, adapter, membrane):
    source, called = reference_rows(adapter, membrane)
    atoms, _, lines = pdb_atoms(frame)
    require(sha(frame) == adapter["prepared_sha256"], "Prepared reference fingerprint mismatch")
    mapped = []
    for key, row in source.items():
        uid = row["residue_uid"]
        serials = [lines[n] for n in row["prepared_atom_lines"]]
        require(serials and all(atoms[s][:2] == (key, row["processed_resname"]) for s in serials),
                "Reference atom correspondence changed")
        if uid in called:
            mapped.append({**called[uid], "atoms": serials})
    return {"schema": "dreamm-viewer/1", "frames": [{"id": "frame-00", "index": 0, "name": "Reference model 0",
        "sha256": sha(frame), "atom_count": len(atoms), "membrane": mapped, "pockets": []}], "sites": []}


def ensemble_scene(frame_data, profile, adapter, membrane, mapping, *, direct_projection=False, quality=None):
    source, called = reference_rows(adapter, membrane)
    uid_to_key = {row["residue_uid"]: key for key, row in source.items()}
    by_uid = {row["residue_uid"]: row for row in source.values()}
    association = defaultdict(set)
    for row in profile["interface_associations"]:
        require(row["reference_uid"] in called, "Unbound membrane interface call")
        association[row["frame"], row["pocket_rank"]].add(row["reference_uid"])
    frames, pocket_index = [], {}
    require(len(frame_data) == len(profile["frames"]) == len(mapping), "Incomplete frame set")
    for index, (data, receipt, profile_frame) in enumerate(zip(frame_data, mapping, profile["frames"], strict=True)):
        name, raw, predictions = data
        meta = receipt if direct_projection else receipt["frame"]
        require(meta["name"] == profile_frame["name"] == name and meta["index"] == profile_frame["frame"] == index
                and meta["sha256"] == sha(raw), "Frame identity or predictor bytes differ")
        atoms, groups, _ = pdb_atoms(raw)
        if direct_projection:
            # This receipt binds the predictor PDB, the CA count and documented
            # preparation-to-predictor residue-name projections by reference UID.
            require(set(groups) == set(source) and len(groups) == meta["ca_residues"]
                    and len(atoms) == meta["atoms"], "Author-locator projection not bijective")
            projection = {row["reference_uid"]: row for row in meta["predictor_label_projection"]}
            for uid, key in uid_to_key.items():
                names = {atoms[serial][1] for serial in groups[key]}
                original = by_uid[uid]["processed_resname"]
                projected = projection.get(uid, {}).get("predictor", original)
                require(names == {projected} or (projected == "HIS" and names == {"HIS"}),
                        f"Unexpected predictor residue {key}")
            bindings = {uid: groups[key] for uid, key in uid_to_key.items()}
        else:
            bindings = receipt["reference_uid_to_atom_serials"]
        require(set(bindings) == set(uid_to_key), "Incomplete frame residue receipt")
        claimed_serials = set()
        for uid, serials in bindings.items():
            require(serials and len(serials) == len(set(serials)) and not claimed_serials.intersection(serials)
                    and all(s in atoms and atoms[s][0] == uid_to_key[uid] for s in serials),
                    "Frame atom receipt does not identify the referenced residue")
            claimed_serials.update(serials)
        mapped = [{**row, "atoms": bindings[uid]} for uid, row in called.items()]
        pockets = []
        accepted = set(profile_frame["accepted"])
        ranks = set()
        for row in rows(predictions):
            rank = int(row["rank"])
            serials = [int(s) for s in row["surf_atom_ids"].split()]
            require(rank > 0 and rank not in ranks and serials and len(serials) == len(set(serials))
                    and set(serials) <= atoms.keys(), "Pocket atom identities are not unique and bound")
            ranks.add(rank)
            uids = sorted(association.get((index, rank), ()))
            require(bool(uids) == (rank in accepted), "Interface classification and association receipt differ")
            p = {"id": f"pocket-{index:02d}-{rank}", "rank": rank, "atoms": serials,
                 "score": row["score"], "probability": row["probability"], "interface_uids": uids}
            pockets.append(p)
            pocket_index[name, rank] = (index, p["id"])
        require(len(pockets) == profile_frame["pockets"] and accepted <= ranks, "Missing predicted pockets")
        frames.append({"id": f"frame-{index:02d}", "index": index, "name": name, "sha256": sha(raw),
                       "atom_count": len(atoms), "membrane": mapped, "pockets": pockets})
    sites = []
    for row in profile["sites"]:
        members = [pocket_index[name, rank] for name, rank in row["pockets"]]
        names = {name for name, _ in row["pockets"]}
        require(names == set(row["frames"]) and len(names) == row["total_conformations"]
                and row["frame_denominator"] == len(frames), "Ranked site occurrence receipt differs")
        rank = row["binding_site"]
        sites.append({"id": f"site-{rank}", "rank": rank, "frames": len(names), "denominator": len(frames),
                      "members": [{"frame": i, "pocket": p} for i, p in members],
                      "score": str(row["highest_score"]), "essa": str(row["ESSA_mean"]),
                      "conservation": str(row["conservation_mean"])})
    return {"schema": "dreamm-viewer/1", "frames": frames, "sites": sites, "quality": quality}
