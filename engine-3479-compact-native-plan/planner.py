#!/usr/bin/env python3
"""Metadata-only stage planner for the fixed Flutter 3.47.9 device graph.
Never downloads an artifact, writes an object/archive, or invokes a linker.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import shlex
import sys

ENGINE = "89c39edfdfae2949f6806e4a315c0c08522238b7"
GRAPH_ARTIFACT = 18380045030
GRAPH_HASHES = {
    "libFlutter.dylib.rsp.exact-in_newline": "c33d511ef1e471349f47078970dd443a3bc2aa70bd50d1e6376642647313957f",
    "all-transitive-archive-edges.json": "8d4cc6b4566a89f03bab741387759b71fcf6e5e9deeaaa7acb3206775400074e",
    "ordered-link-object-census.json": "a520e1e92adb800fbc70b6372991c9a176206f50f9e3c40ccdb8b6f0d398bf93",
    "link-command.txt": "297d5472b9d3f8e3549a3375d8a799ce30d27c49e40416bf2d4c3a257135f6c8",
    "ninja-commands.txt": "3da655bd49036349d71ffbf98036491c7450ae54d97131b8bd86296c9eadf0b3",
}
EXPANDED_HASH = "3e080ac837ef7ef6eef8a743dff0a47a88cc5abff2e0ba086968a039881526c2"
ARCHIVES = {
    "obj/flutter/third_party/libjpeg-turbo/libjpeg.a": 44,
    "obj/flutter/third_party/libjpeg-turbo/libsimd.a": 1,
    "obj/flutter/third_party/expat/libexpat.a": 3,
    "obj/flutter/skia/modules/skcms/libskcms.a": 2,
    "obj/flutter/third_party/freetype2/libfreetype2.a": 24,
    "obj/flutter/third_party/dart/runtime/libdart_aotruntime.a": 4,
}
BASE_ARTIFACT = 18382870873
BASE_HASHES = {
    "ledger-summary.json": "ba25f78ea8b55aa5e0a6f2afb9b6f14d3af4f3f8f78d045d2d6d283c7eaed589",
    "ordered-target-ledger.json": "826056b8196fa80d35b90e5a0a5308eef63dacd253b6d71ebcfd1a0516e871d5",
    "retention-zip-ledger.json": "ecae0be06759f82a43cad51edb1549a3fbfae6be892d655015d8d7786d87a378",
}
BASE_PROFILES = {"original", "original-generated", "source-header-port",
                 "source-include-port", "source-security-port", "source-dependency-port"}
ACCEPT = {"verified-native-and-raw", "verified-generated-version-native-and-raw",
          "verified-native-only-raw-regeneration-match", "verified-generated-profile-native-and-raw"}
REJECT = {"capacity-withheld-native-and-raw", "capacity-withheld-native-candidate",
          "source-compile-failed", "driver-failed", "verification-error",
          "cabi-suspicious", "verified-ir-only", "raw-target-check-failed", "replay-byte-mismatch"}

class PlanError(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise PlanError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(value, what="sha256"):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value), "invalid " + what)
    return value

def positive(value, what):
    require(type(value) is int and value > 0, "invalid positive " + what)
    return value

def path(value, *, target=False, archive=False):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._+/-]+", value), "unsafe path: " + repr(value))
    require(not value.startswith("/") and all(p not in ("", ".", "..") for p in value.split("/")),
            "noncanonical path: " + value)
    if target or archive:
        require(value.startswith("obj/") and value.endswith(".a" if archive else ".o"), "invalid graph path: " + value)
    return value

def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key: " + key)
        out[key] = value
    return out

def json_data(raw):
    try:
        return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=no_duplicates,
                          parse_constant=lambda x: (_ for _ in ()).throw(PlanError("nonfinite JSON " + x)))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise PlanError("invalid JSON: " + str(exc)) from exc

def pinned(files, hashes):
    for name, expected in hashes.items():
        require(name in files and sha(files[name]) == digest(expected), "missing or incorrect pinned file: " + name)

def parse_graph(files, *, hashes=GRAPH_HASHES, archives=ARCHIVES, expanded_hash=EXPANDED_HASH,
                count=3070, direct_count=2992):
    """Alternate pins are injectable only for unit-test fixtures, never CLI."""
    pinned(files, hashes)
    raw = files["libFlutter.dylib.rsp.exact-in_newline"]
    try:
        rsp = raw.decode("utf-8", "strict").splitlines()
    except UnicodeError as exc:
        raise PlanError("invalid response encoding") from exc
    # Actual graph has newline-separated exact paths; refuse CR/blank/whitespace.
    require(raw in ("\n".join(rsp).encode(), ("\n".join(rsp) + "\n").encode()), "noncanonical response file")
    edges = json_data(files["all-transitive-archive-edges.json"])
    census_rows = json_data(files["ordered-link-object-census.json"])
    require(isinstance(edges, dict) and isinstance(census_rows, list), "bad graph shape")
    census = {}
    for row in census_rows:
        key = path(row["target"], target=True)
        require(key not in census, "duplicate census target: " + key)
        census[key] = row
    require(set(k for k, v in edges.items() if v.get("link_input_archive") is True) == set(archives),
            "unexpected link-input archive set")
    ordered, flat, archive_order = [], [], []
    for item in rsp:
        if item.endswith(".a"):
            a = path(item, archive=True)
            require(a in archives, "unrecognized archive: " + a)
            edge = edges[a]
            require(edge.get("rule") == "alink", "wrong archive rule: " + a)
            members = edge.get("ordered_explicit_inputs")
            require(isinstance(members, list) and len(members) == archives[a], "wrong archive membership count: " + a)
            members = [path(x, target=True) for x in members]
            # ar stores basenames; collisions must not silently overwrite one member.
            require(len({pathlib.PurePosixPath(x).name for x in members}) == len(members),
                    "ambiguous archive member basename: " + a)
            archive_order.append(a)
            ordered.append({"kind": "archive", "path": a, "members": members})
            flat.extend(members)
        else:
            p = path(item, target=True)
            ordered.append({"kind": "object", "path": p})
            flat.append(p)
    require(archive_order == list(archives), "archive filelist order changed")
    require(sum(x["kind"] == "object" for x in ordered) == direct_count, "wrong direct object count")
    require(len(rsp) == len(set(rsp)), "duplicate filelist entry")
    require(len(flat) == len(set(flat)) == len(census) == count and set(flat) == set(census),
            "expanded filelist duplicate, missing, or extra object")
    require(sha(("\n".join(flat) + "\n").encode()) == digest(expanded_hash), "expanded original order mismatch")
    commands = {}
    for line in files["ninja-commands.txt"].decode("utf-8", "strict").splitlines():
        try:
            argv = shlex.split(line)
        except ValueError:
            continue  # Non-compile shell action; never execute Ninja text.
        if "-c" not in argv or "-o" not in argv:
            continue
        oi = argv.index("-o") + 1
        if oi == len(argv) or argv[oi] not in census:
            continue
        t = argv[oi]
        require(t not in commands or commands[t] == argv, "ambiguous historical compiler command: " + t)
        commands[t] = argv
    return {"ordered": ordered, "flat": flat, "census": census, "commands": commands, "rsp_sha256": sha(raw),
            "expanded_sha256": expanded_hash, "link_command_sha256": sha(files["link-command.txt"])}

def platform(value):
    # Both actual schemas: normalized v7 string and producer LC_BUILD_VERSION tuples.
    require(value == "iOS15 ARM64 MH_OBJECT" or value == [[2, 983040]],
            "unexpected candidate native platform: " + repr(value))
    return "iOS15 ARM64 MH_OBJECT"

def zip_record(row):
    return {"artifact_id": positive(row["artifact_id"], "artifact_id"),
            "zip_sha256": digest(row["zip_sha256"], "artifact ZIP sha"),
            "zip_bytes": positive(row["zip_bytes"], "artifact ZIP bytes"),
            "expires_at": row.get("expires_at")}

def pack_info(row):
    require(isinstance(row, dict), "packed receipt absent")
    return {"container_sha256": digest(row["container_sha256"], "packed container sha"),
            "tar_sha256": digest(row["tar_sha256"], "inner tar sha"),
            "packed_payload_bytes": positive(row["packed_payload_bytes"], "packed bytes"),
            "packed_members": positive(row["packed_members"], "packed member count")}

def native_candidate(target, profile, row, artifact, manifest, *,
                     native_member=None, packed=None, manifest_artifact=None,
                     raw_retained=True, canonical=False, source_schema="v7"):
    target = path(target, target=True)
    layout = row.get("payload_layout") or "zip"
    require(layout in ("zip", "tar.zst"), "unsupported payload layout: " + repr(layout))
    member = path(native_member or "native/" + target)
    require(member.endswith(".o"), "native member is not object path")
    info = {"target": target, "profile": profile, "canonical_eligible": bool(canonical),
            "artifact": artifact, "manifest": path(manifest),
            "manifest_artifact": manifest_artifact or artifact,
            "native_member": member, "native_sha256": digest(row["native_sha256"], "native sha"),
            "native_bytes": positive(row["native_bytes"], "native bytes"),
            "native_platform": platform(row["native_platform"]),
            "raw_retained": raw_retained, "raw_sha256": digest(row["raw_sha256"], "raw sha"),
            "raw_bytes": positive(row["raw_bytes"], "raw bytes"),
            "raw_lto_link_verified": False, "payload_layout": layout,
            "payload_container": None, "packed": None, "source_schema": source_schema}
    if layout == "tar.zst":
        info["payload_container"] = path(row["payload_container"])
        require(info["payload_container"] == "verified-payloads.tar.zst", "unexpected packed container")
        info["packed"] = pack_info(packed)
    for key in ("source_sha256", "source_ported_sha256", "dependency_patch_sha256",
                "abi_equivalence_proof_sha256", "generated_header_sha256"):
        if row.get(key) is not None:
            info[key] = digest(row[key], key)
    if "source_blob_sha" in row and row["source_blob_sha"] is not None:
        require(isinstance(row["source_blob_sha"], str) and re.fullmatch(r"[0-9a-f]{40}", row["source_blob_sha"]),
                "invalid source blob hash")
        info["source_blob_sha"] = row["source_blob_sha"]
    info["candidate_id"] = f"{artifact['artifact_id']}:{info['native_sha256']}:{profile}"
    return info

def add_candidate(catalog, candidate, graph):
    t = candidate["target"]
    require(t in graph["census"], "candidate target outside exact graph: " + t)
    records = catalog.setdefault(t, {})
    key = candidate["candidate_id"]
    require(key not in records, "duplicate candidate identity: " + t + " " + key)
    records[key] = candidate

def base_catalog(files, graph, *, hashes=BASE_HASHES):
    pinned(files, hashes)
    ledger = json_data(files["ordered-target-ledger.json"])
    summary = json_data(files["ledger-summary.json"])
    retention = json_data(files["retention-zip-ledger.json"])
    require(summary.get("engine") == ENGINE and summary.get("graph_artifact_id") == GRAPH_ARTIFACT,
            "v7 engine/graph mismatch")
    artifacts, receipt_map = {}, {}
    for r in retention:
        z = zip_record(r)
        require(z["artifact_id"] not in artifacts, "duplicate retention artifact")
        artifacts[z["artifact_id"]] = z
    for r in summary["receipts"]:
        aid = positive(r["artifact_id"], "receipt artifact")
        require(aid in artifacts and artifacts[aid]["zip_sha256"] == r["zip_sha256"], "receipt ZIP identity mismatch")
        require(aid not in receipt_map, "duplicate receipt artifact")
        receipt_map[aid] = r
    catalog, seen = {}, set()
    for row in ledger:
        t = path(row["target"], target=True)
        require(t in graph["census"] and t not in seen, "duplicate/extra base ledger target: " + t)
        seen.add(t)
        g = graph["census"][t]
        require(row["scope"] == g["scope"] and row["rule"] == g["rule"]
                and row["source_inputs"] == g["original_inputs"], "base graph row mismatch: " + t)
        status = row["status"]
        if status == "missing":
            require("artifact" not in row and "native_sha256" not in row, "missing row claims payload")
            continue
        require(status in BASE_PROFILES, "unknown base profile: " + status)
        aid = positive(row["artifact"], "base row artifact")
        require(aid in artifacts and aid in receipt_map and artifacts[aid]["zip_sha256"] == row["artifact_sha256"],
                "base row artifact mismatch: " + t)
        receipt = receipt_map[aid]
        require(receipt["kind"] == status, "base receipt profile mismatch: " + t)
        mid = receipt.get("manifest_receipt_artifact") or aid
        require(mid in artifacts, "missing manifest receipt archive")
        c = native_candidate(t, status, row, artifacts[aid], receipt["manifest"],
                             packed=receipt.get("packed_receipt"), manifest_artifact=artifacts[mid],
                             canonical=status in ("original", "original-generated"))
        if "production" in row:
            c["production"] = row["production"]
        add_candidate(catalog, c, graph)
    require(seen == set(graph["census"]), "base ledger coverage mismatch")
    require(collections.Counter(row["status"] for row in ledger) == summary["counts"],
            "base ledger status totals differ")
    return catalog

def latest_catalog_add(catalog, graph, descriptor, manifest_raw, summary_raw, lock):
    """Caller supplies ONLY extracted metadata. Staging must later verify full outer ZIP and re-check these hashes."""
    artifact = zip_record(descriptor)
    require(lock.get("artifact_id") == artifact["artifact_id"] and lock.get("zip_sha256") == artifact["zip_sha256"]
            and lock.get("zip_bytes") == artifact["zip_bytes"], "receipt lock identity mismatch")
    require(sha(manifest_raw) == digest(lock["manifest_sha256"]) and sha(summary_raw) == digest(lock["summary_sha256"]),
            "receipt metadata hash mismatch")
    rows, summary = json_data(manifest_raw), json_data(summary_raw)
    require(isinstance(rows, list) and isinstance(summary, dict), "unsupported compact receipt schema")
    require(summary.get("engine") == ENGINE and summary.get("graph_artifact_id") == GRAPH_ARTIFACT,
            "receipt engine/graph mismatch")
    if summary.get("graph_artifact_sha256") is not None:
        require(summary["graph_artifact_sha256"] == "5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e",
                "receipt graph ZIP SHA mismatch")
    if "compiler_revision" in summary:
        require(summary["compiler_revision"] == "80743bd43fd5b38fedc503308e7a652e23d3ec93", "wrong older Clang pin")
    counts, seen, accepted, accepted_seen = collections.Counter(), set(), 0, set()
    pack = None
    if summary.get("payload_layout") == "tar.zst":
        pack = pack_info({"container_sha256": summary["packed_payload_sha256"],
                          "tar_sha256": summary["inner_tar_sha256"],
                          "packed_payload_bytes": summary["packed_payload_bytes"],
                          "packed_members": summary["packed_members"]})
        require(summary.get("all_inner_members_roundtrip_verified") is True, "packed receipt roundtrip not verified")
    for r in rows:
        t = path(r["target"], target=True)
        require(t in graph["census"] and t not in seen, "duplicate/extra compact receipt target: " + t)
        seen.add(t)
        status = r["status"]
        counts[status] += 1
        require(status in ACCEPT or status in REJECT, "unrecognized producer status: " + status)
        if status in REJECT:
            continue
        accepted += 1
        accepted_seen.add(t)
        require(t in graph["commands"] and r.get("historical_driver") == graph["commands"][t],
                "compact receipt actual graph driver mismatch: " + t)
        actual = r.get("actual_driver")
        require(isinstance(actual, list) and len(actual) > 2 and "-target" in actual
                and actual[actual.index("-target")+1] == "arm64-apple-ios15.0"
                and "-o" in actual and actual[actual.index("-o")+1] == t,
                "compact receipt actual device command mismatch: " + t)
        historical = graph["commands"][t]
        old_work = "/home/runner/work/_temp/engine-3479-pure-linux"
        require(historical[0].startswith(old_work + "/"), "unexpected original compiler prefix")
        suffix = historical[0][len(old_work):]
        require(actual[0].endswith(suffix), "actual compiler path suffix mismatch")
        new_work = actual[0][:-len(suffix)]
        require(bool(new_work) and actual == [v.replace(old_work, new_work) for v in historical]
                and r.get("path_only_rebase") is True, "compact receipt command changed beyond path rebase")
        digest(r["source_sha256"], "compact source SHA")
        family = descriptor["profile"]
        if status == "verified-native-only-raw-regeneration-match":
            require(family == "source-header-port", "native-only profile not explicitly modified")
            require(r.get("raw_retained") is False and r.get("raw_lto_link_verified") is False
                    and r.get("raw_regeneration_match") is True
                    and r.get("raw_regenerated_sha256") == r["raw_sha256"]
                    and r.get("raw_regenerated_bytes") == r["raw_bytes"]
                    and r.get("deterministic_raw_regeneration_exit") == 0
                    and r.get("raw_regeneration_actual_driver") == actual
                    and r.get("retained_payload_kinds") == ["native"], "native-only replay evidence incomplete")
            require(r.get("canonical_eligible") is False, "native-only modified row claimed canonical")
            profile, raw_retained, canonical = "source-header-port-native-only", False, False
        elif status == "verified-generated-version-native-and-raw":
            require(family == "original" and summary.get("generated_version_credit_separate") is True
                    and r.get("generated_source") is True and r.get("canonical_eligible_generated") is True
                    and t == "obj/BUILD_DIR/gen/flutter/third_party/dart/runtime/libdart_aotruntime.version.o",
                    "generated version profile mismatch")
            digest(r["generator_receipt_sha256"], "Dart version generator receipt SHA")
            profile, raw_retained, canonical = "original-generated", True, True
        elif status == "verified-native-and-raw":
            require(family in BASE_PROFILES, "unknown dual-retained profile")
            profile, raw_retained, canonical = family, True, family in ("original", "original-generated")
            if not canonical:
                require(r.get("canonical_eligible") is False, "modified row claimed canonical")
        else:
            raise PlanError("generated/shader alternate needs explicit adapter and member paths")
        require(r.get("payload_layout") == summary.get("payload_layout") == "tar.zst", "row and summary packed layout mismatch")
        if raw_retained:
            require(r.get("retained_payload_kinds") == ["raw", "native"], "dual-retained receipt member kinds mismatch")
        c = native_candidate(t, profile, r, artifact, descriptor["manifest"], packed=pack,
                             raw_retained=raw_retained, canonical=canonical, source_schema="compact")
        c["manifest_sha256"] = digest(lock["manifest_sha256"])
        c["summary_sha256"] = digest(lock["summary_sha256"])
        c["summary_member"] = path(descriptor["summary"])
        c["historical_driver_sha256"] = sha(json.dumps(historical, separators=(",",":")).encode())
        c["actual_driver_sha256"] = sha(json.dumps(actual, separators=(",",":")).encode())
        if not raw_retained:
            c["raw_regeneration_verified"] = True
        add_candidate(catalog, c, graph)
    if "counts" in summary:
        require(dict(counts) == summary["counts"], "producer counts mismatch")
    require(accepted == descriptor["accepted_targets"] and accepted_seen == set(descriptor["expected_targets"]),
            "unexpected accepted target identity/count")
    require(seen - accepted_seen == set(descriptor.get("expected_nonaccepted_targets", [])),
            "unexpected rejected target identities")
    return accepted

def shader_catalog_add(catalog, graph, descriptor, manifest_raw, lock):
    """Actual distinct generated production profile; never canonical original Apple compiler output."""
    artifact = zip_record(descriptor)
    require(lock.get("artifact_id") == artifact["artifact_id"] and lock.get("zip_sha256") == artifact["zip_sha256"]
            and lock.get("zip_bytes") == artifact["zip_bytes"], "shader receipt lock identity mismatch")
    require(sha(manifest_raw) == digest(lock["manifest_sha256"]), "shader metadata hash mismatch")
    r = json_data(manifest_raw)
    t = path(r["target"], target=True)
    require(r["schema"] == "older-3479-verified-generated-shader-payload-profile-v1"
            and r["engine"] == ENGINE and r["original_graph_artifact"] == GRAPH_ARTIFACT
            and r["status"] == "verified-generated-profile-native-and-raw"
            and type(r["canonical_credit"]) is int and r["canonical_credit"] == 0 and r["canonical_original_candidate"] is False
            and r["generated_profile_distinct"] is True and r["original_driver_path_rebase_only"] is True
            and t == descriptor["target"], "invalid shader profile identity")
    require(r["native_path"] == "generated-profile-native/" + t
            and r["raw_path"] == "generated-profile-raw/" + t, "shader profile member path mismatch")
    require(r["native_sha256"] == descriptor["native_sha256"] and r["raw_sha256"] == descriptor["raw_sha256"]
            and r["native_bytes"] == descriptor["native_bytes"] and r["raw_bytes"] == descriptor["raw_bytes"],
            "shader profile payload identity mismatch")
    payload = digest(r["payload_sha256"], "generated shader payload hash")
    require(r["native_readback_sha256"] == payload == r["raw_readback_sha256"]
            and r["payload_bytes"] == r["length_value"] and r["compile_exit"] == r["lower_exit"] == 0,
            "shader payload proof mismatch")
    c = native_candidate(t, "generated-shader-profile", r, artifact, "manifest.json",
                         native_member=r["native_path"], raw_retained=True, canonical=False,
                         source_schema="generated-shader-profile")
    c["raw_member"] = path(r["raw_path"])
    c["generated_source_sha256"] = digest(r["generated_source_sha256"])
    c["old_source_admission_sha256"] = digest(r["old_source_admission_sha256"])
    c["manifest_sha256"] = digest(lock["manifest_sha256"])
    c["physical_gpu_verified"] = False
    add_candidate(catalog, c, graph)

def draft_selection(catalog, graph):
    """Proposal only, no selected plan until separately provided explicit selection."""
    return [{"target": t, "candidate_id": next(iter(catalog[t]))} for t in graph["flat"]
            if len(catalog.get(t, {})) == 1]

def select_plan(graph, catalog, selection):
    require(isinstance(selection, list), "selection must be explicit list")
    chosen = {}
    for row in selection:
        require(isinstance(row, dict) and set(row) == {"target", "candidate_id"}, "malformed explicit selection row")
        t, cid = path(row["target"], target=True), row["candidate_id"]
        require(t not in chosen, "duplicate explicit selection for target: " + t)
        require(t in catalog and isinstance(cid, str) and cid in catalog[t], "selection unavailable or unknown: " + t)
        chosen[t] = catalog[t][cid]
    issues = []
    for t in graph["flat"]:
        if t in chosen:
            continue
        options = sorted(catalog.get(t, {}))
        issues.append({"target": t, "reason": "missing" if not options else ("ambiguous" if len(options)>1 else "unselected"),
                       "available_candidate_ids": options})
    original_entries, reconstruction = [], []
    for entry in graph["ordered"]:
        if entry["kind"] == "object":
            t = entry["path"]
            original_entries.append({"kind": "object", "path": t, "candidate": chosen.get(t)})
        else:
            members = [{"target": x, "candidate": chosen.get(x)} for x in entry["members"]]
            complete = all(x["candidate"] is not None for x in members)
            original_entries.append({"kind": "archive", "path": entry["path"], "members": members, "complete": complete})
            reconstruction.append({"path": entry["path"], "members": members, "complete": complete,
                                   "reconstruct_only_if_complete": True,
                                   "member_order": [x["target"] for x in members]})
    artifacts = {}
    for candidate in chosen.values():
        for z in (candidate["artifact"], candidate["manifest_artifact"]):
            aid = z["artifact_id"]
            require(aid not in artifacts or artifacts[aid] == z, "conflicting selected artifact metadata")
            artifacts[aid] = z
    # A complete metadata plan authorizes neither payload admission nor a link.
    ready = not issues and all(x["complete"] for x in reconstruction)
    counts = collections.Counter(x["profile"] for x in chosen.values())
    return {"engine": ENGINE, "graph_artifact_id": GRAPH_ARTIFACT, "metadata_plan_complete": ready,
            "payload_admission_verified": False, "link_permitted": False, "strict_link_verified": False,
            "raw_lto_link_verified": False, "original_rsp_sha256": graph["rsp_sha256"],
            "expanded_order_sha256": graph["expanded_sha256"], "link_command_sha256": graph["link_command_sha256"],
            "ordered_entries": original_entries, "archive_reconstruction": reconstruction,
            "selected_target_count": len(chosen), "required_target_count": len(graph["flat"]),
            "profile_counts": dict(counts), "issues": issues, "artifacts": list(artifacts.values()),
            "native_payload_bytes_selected": sum(x["native_bytes"] for x in chosen.values()),
            "selected_artifact_zip_bytes": sum(z["zip_bytes"] for z in artifacts.values()),
            "later_stage": {"require_full_artifact_zip_sha_crc": True, "require_inner_tar_sha_member_validation": True,
                            "require_exact_native_sha_size_macho_platform": True, "original_six_archives_only": True,
                            "allow_partial_archive": False, "allow_coalescing": False,
                            "zip_hydration_policy": "one verified artifact at a time; temporary native files only"}}

def read_named(directory, names):
    out = {}
    root = directory.resolve(strict=True)
    for name in names:
        f = directory / path(name)
        require(f.is_file() and not f.is_symlink() and f.resolve(strict=True).is_relative_to(root),
                "metadata path missing or escapes directory: " + name)
        out[name] = f.read_bytes()
    return out

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--graph-dir", type=pathlib.Path, required=True)
    p.add_argument("--v7-dir", type=pathlib.Path, required=True)
    p.add_argument("--receipt-dir", type=pathlib.Path, help="metadata-only per-ID dirs with receipt-lock.json")
    p.add_argument("--shader-receipt-dir", type=pathlib.Path, help="optional distinct source-derived production shader manifests")
    p.add_argument("--selection", type=pathlib.Path, help="explicit JSON selection; absence emits draft only")
    p.add_argument("--output", type=pathlib.Path, required=True)
    args = p.parse_args(argv)
    graph = parse_graph(read_named(args.graph_dir, GRAPH_HASHES))
    catalog = base_catalog(read_named(args.v7_dir, BASE_HASHES), graph)
    if args.receipt_dir is not None:
        # Repository-reviewed descriptors; all known receipts required when using extension dir.
        descriptors = json_data(pathlib.Path(__file__).with_name("known_receipts.json").read_bytes())
        require(isinstance(descriptors, list) and len({x["artifact_id"] for x in descriptors}) == len(descriptors),
                "duplicate receipt descriptor")
        for descriptor in descriptors:
            directory = args.receipt_dir / str(positive(descriptor["artifact_id"], "receipt id"))
            metadata = read_named(directory, [descriptor["manifest"], descriptor["summary"], "receipt-lock.json"])
            latest_catalog_add(catalog, graph, descriptor, metadata[descriptor["manifest"]],
                               metadata[descriptor["summary"]], json_data(metadata["receipt-lock.json"]))
    if args.shader_receipt_dir is not None:
        descriptors = json_data(pathlib.Path(__file__).with_name("shader_receipts.json").read_bytes())
        require(isinstance(descriptors, list) and len({x["artifact_id"] for x in descriptors}) == len(descriptors),
                "duplicate shader descriptor")
        for descriptor in descriptors:
            directory = args.shader_receipt_dir / str(positive(descriptor["artifact_id"], "shader receipt id"))
            metadata = read_named(directory, ["manifest.json", "receipt-lock.json"])
            shader_catalog_add(catalog, graph, descriptor, metadata["manifest.json"], json_data(metadata["receipt-lock.json"]))
    if args.selection is None:
        draft = draft_selection(catalog, graph)
        preview = select_plan(graph, catalog, draft)
        result = {"engine": ENGINE, "draft_only": True, "link_permitted": False,
                  "metadata_plan_complete": False, "requires_explicit_review": True,
                  "proposal": draft, "proposed_count": len(draft),
                  "unresolved": preview["issues"]}
    else:
        result = select_plan(graph, catalog, json_data(args.selection.read_bytes()))
    # Exclusive create avoids overwriting a previous plan or leaving a stale result under a reused path.
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    if args.selection is not None and not result["metadata_plan_complete"]:
        return 2
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (PlanError, KeyError, TypeError, OSError) as exc:
        print("FAIL-CLOSED:", exc, file=sys.stderr)
        sys.exit(1)
