#!/usr/bin/env python3
"""Run the pinned metadata audit against local verified ZIP and compact files.
No runner, external downloads, materialized native objects, or linker invocation."""
import argparse, collections, io, json, pathlib, zipfile
import planner as m
import checkpoint_adapter as a
P=pathlib.Path(__file__).resolve().parent
def checked_zip(path,size,digest):
    b=path.read_bytes()
    m.require(len(b)==size and m.sha(b)==digest,"wrong ZIP identity "+str(path))
    z=zipfile.ZipFile(io.BytesIO(b))
    m.require(len(z.namelist())==len(set(z.namelist())) and z.testzip() is None,"invalid ZIP members")
    return z
def dump_exclusive(path,data):
    with path.open("x") as f:json.dump(data,f,indent=2,sort_keys=True);f.write("\n")
def main():
    p=argparse.ArgumentParser()
    for key in ("graph-zip","v7-zip","prior-zip-dir","alternate-zip-dir","checkpoint-dir","audit-output"):
        p.add_argument("--"+key,type=pathlib.Path,required=True)
    p.add_argument("--selection-output",type=pathlib.Path)
    p.add_argument("--include-corrected-ax-splash",action="store_true")
    args=p.parse_args()
    g=checked_zip(args.graph_zip,707975,"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e")
    graph=m.parse_graph({x:g.read(x) for x in m.GRAPH_HASHES})
    v=checked_zip(args.v7_zip,1734705,"2f3e512823409da928ea129e5203d1f43afe49598abdb0dbfd2e5ca823318a5a")
    catalog=m.base_catalog({x:v.read(x) for x in m.BASE_HASHES},graph)
    base_rows={r["target"]:r for r in m.json_data(v.read("ordered-target-ledger.json"))}
    for d in m.json_data((P/"known_receipts.json").read_bytes()):
        z=checked_zip(args.prior_zip_dir/(str(d["artifact_id"])+".zip"),d["zip_bytes"],d["zip_sha256"])
        raw,summary=z.read(d["manifest"]),z.read(d["summary"])
        lock={k:d[k] for k in ["artifact_id","zip_bytes","zip_sha256"]}
        lock.update(manifest_sha256=m.sha(raw),summary_sha256=m.sha(summary))
        m.latest_catalog_add(catalog,graph,d,raw,summary,lock)
    idx=m.json_data((args.checkpoint_dir/"index.json").read_bytes())
    compressed={f["path"]:(args.checkpoint_dir/m.path(f["path"])).read_bytes() for f in idx["files"]}
    plan,selections=a.build_checkpoint(graph,catalog,base_rows,idx,compressed)
    alts=[]
    for d in a.ALT_SWIFT:
        z=checked_zip(args.alternate_zip_dir/(str(d["artifact_id"])+".zip"),d["zip_bytes"],d["zip_sha256"])
        alts.append(a.alternate_swift(d,z,graph,catalog))
    for d in [*m.json_data((P/"shader_receipts.json").read_bytes()),a.COMPUTE]:
        z=checked_zip(args.alternate_zip_dir/(str(d["artifact_id"])+".zip"),d["zip_bytes"],d["zip_sha256"])
        alts.append(a.shader_alternate(d,z,graph,catalog,test_only=d==a.COMPUTE))
    if args.include_corrected_ax_splash:
        missing=[x["target"] for x in plan["issues"] if x["target"] not in {r["target"] for r in alts}]
        for d in a.ALT_PORTS:
            z=checked_zip(args.alternate_zip_dir/(str(d["artifact_id"])+".zip"),d["zip_bytes"],d["zip_sha256"])
            alts.append(a.corrected_port_alternate(d,z,missing))
    m.require(len({x["target"] for x in alts})==len(alts),"alternate overlap")
    missing=[x["target"] for x in plan["issues"] if x["target"] not in {a["target"] for a in alts}]
    summary={k:v for k,v in plan.items() if k not in ("ordered_entries","archive_reconstruction","artifacts")}
    summary.update(original_rsp_entries=len(graph["ordered"]),expanded_slots=len(graph["flat"]),
       historical_compiler_commands=len(graph["commands"]),
       archive_summary=[{"path":x["path"],"member_count":len(x["members"]),"complete":x["complete"],
          "ordered_member_sha256":m.sha(("\n".join(x["member_order"])+"\n").encode())} for x in plan["archive_reconstruction"]],
       alternates=alts,alternate_count=len(alts),unrepresented_after_alternate_coverage=missing)
    dump_exclusive(args.audit_output,summary)
    if args.selection_output:dump_exclusive(args.selection_output,selections)
if __name__=="__main__":main()
