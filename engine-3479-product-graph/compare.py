#!/usr/bin/env python3
"""Exact old census replay and release-mode graph delta; no object reuse approval."""
import sys,json,pathlib,zipfile,hashlib,re,shlex,collections
P=pathlib.Path
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return p.read_bytes()
def j(p):return json.loads(read(p))
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")
def norm(s,work):
    # Normalize only known runner temp work root, not arbitrary source paths.
    s=s.replace(str(work),"<WORK>")
    return s.replace("/home/runner/work/_temp/engine-3479-pure-linux","<WORK>")
def cmds(s,work):
    ans={}
    for line in s.splitlines():
        try:a=shlex.split(norm(line,work))
        except ValueError:continue
        if "-o" not in a:continue
        i=a.index("-o")
        if i+1>=len(a) or not a[i+1].endswith(".o"):continue
        key=a[i+1]
        assert key not in ans or ans[key]==a,(key,ans.get(key),a)
        ans[key]=a
    return ans
def flags(a):return sorted(s for s in a if s.startswith("-D"))
def profiles(a,work):
    c=cmds(a,work); rt={k:v for k,v in c.items() if k.startswith(("obj/flutter/third_party/dart/runtime/","obj/BUILD_DIR/gen/flutter/third_party/dart/runtime/")) and "-DDART_PRECOMPILED_RUNTIME" in v};return {
      "all_object_commands":len(c),"dart_runtime_object_commands":len(rt),
      "dart_runtime_product":sum("-DPRODUCT" in v for v in rt.values()),
      "dart_runtime_aot":sum("-DDART_PRECOMPILED_RUNTIME" in v for v in rt.values()),
      "dart_runtime_perfetto":sum("-DSUPPORT_PERFETTO" in v for v in rt.values()),
      "dart_runtime_shared":sum("-DDART_SHARED_LIB" in v for v in rt.values())}
mode,aa,bb,work,out=sys.argv[1:];a=P(aa);b=P(bb);work=P(work);out=P(out)
if mode=="baseline":
    assert sha(read(b))=="5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e"
    with zipfile.ZipFile(b) as z:
        assert z.testzip() is None
        orig=z.read("libFlutter.dylib.rsp.exact-in_newline");now=read(a/"libFlutter.dylib.rsp.exact-in_newline")
        assert orig==now and sha(orig)=="c33d511ef1e471349f47078970dd443a3bc2aa70bd50d1e6376642647313957f"
        old_census=json.loads(z.read("ordered-link-object-census.json"))
        new_census=j(a/"ordered-link-object-census.json")
        assert {r["target"] for r in old_census}=={r["target"] for r in new_census} and len(new_census)==3070
        oldcmd=cmds(z.read("ninja-commands.txt").decode(),work);newcmd=cmds((a/"ninja-commands.txt").read_text(),work)
        assert oldcmd.keys()==newcmd.keys()
        changes=[k for k in sorted(oldcmd) if oldcmd[k]!=newcmd[k]]
        for n in ("class_table","dart"):
            t=f"obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.{n}.o"
            assert t in oldcmd and t in newcmd and oldcmd[t]==newcmd[t] and "-DPRODUCT" not in newcmd[t]
        rec={"original_artifact":18380045030,"archive_sha256":sha(read(b)),"historical_rsp_sha256":sha(orig),"reproduced_rsp_sha256":sha(now),"same_object_slots":len(new_census),"same_compile_command_targets":len(oldcmd),"normalized_exact_commands":len(oldcmd)-len(changes),"changed_command_targets":changes,"historical_profiles":profiles(z.read("ninja-commands.txt").decode(),work),"reproduced_profiles":profiles((a/"ninja-commands.txt").read_text(),work)}
        save(out/"historical-baseline-receipt.json",rec);print("ACTUAL_HISTORICAL_BASELINE",json.dumps(rec),flush=True)
elif mode=="delta":
    ac=cmds((a/"ninja-commands.txt").read_text(),work);bc=cmds((b/"ninja-commands.txt").read_text(),work)
    at={r["target"]:r for r in j(a/"ordered-link-object-census.json")};bt={r["target"]:r for r in j(b/"ordered-link-object-census.json")}
    ae=j(a/"all-transitive-original-edges.json");be=j(b/"all-transitive-original-edges.json")
    shared=set(at)&set(bt);rem=set(at)-set(bt);add=set(bt)-set(at)
    shared_cmd=set(ac)&set(bc);changed={k for k in shared_cmd if ac[k]!=bc[k]}
    changed_edges={k for k in ae.keys()&be.keys() if (ae[k]["rule"],ae[k]["inputs"],ae[k]["bindings"])!=(be[k]["rule"],be[k]["inputs"],be[k]["bindings"])}
    # Graph-level invalidation propagation: includes changed actions, input lists,
    # and binding values, not just directly recompiled Dart targets.
    dirty=set(changed)|changed_edges|(be.keys()-ae.keys())
    rev=collections.defaultdict(set)
    for k,e in be.items():
        for v in e["inputs"].values():
            for dep in v:rev[dep].add(k)
    queue=collections.deque(dirty)
    while queue:
        dep=queue.popleft()
        for consumer in rev.get(dep,()):
            if consumer not in dirty:dirty.add(consumer);queue.append(consumer)
    rows=[]
    for k in sorted(set(at)|set(bt)):
        old=ac.get(k);new=bc.get(k)
        row={"target":k,"status":"added" if k in add else "removed" if k in rem else "command-changed" if k in changed else "graph-dirty" if k in dirty else "unchanged-no-reuse-credit" if old and new else "no-direct-command-parsed-no-reuse-credit","old_command_sha256":sha(json.dumps(old,separators=(",",":")).encode()) if old else None,"new_command_sha256":sha(json.dumps(new,separators=(",",":")).encode()) if new else None}
        if old and new and old!=new:row.update(old_defines=flags(old),new_defines=flags(new),added_defines=sorted(set(flags(new))-set(flags(old))),removed_defines=sorted(set(flags(old))-set(flags(new))))
        rows.append(row)
    save(out/"target-delta.json",rows)
    aa=profiles((a/"ninja-commands.txt").read_text(),work);ba=profiles((b/"ninja-commands.txt").read_text(),work)
    assert aa["dart_runtime_product"]==0 and ba["dart_runtime_product"]>0
    for n in ("class_table","dart"):
        t=f"obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.{n}.o"
        assert t in ac and t in bc and "-DPRODUCT" in bc[t] and "-DPRODUCT" not in ac[t]
        assert "-DSUPPORT_PERFETTO" in ac[t] and "-DSUPPORT_PERFETTO" not in bc[t]
    summary={"baseline":j(a/"summary.json"),"product":j(b/"summary.json"),"baseline_profile":aa,"product_profile":ba,"removed_link_slots":sorted(rem),"added_link_slots":sorted(add),"shared_link_slots":len(shared),"shared_link_slots_command_changed":len(changed&shared),"shared_link_slots_graph_dirty":len(dirty&shared),"transitive_changed_edges":len(changed_edges),"transitive_dirty_nodes":len(dirty),"all_target_status_counts":dict(collections.Counter(r["status"] for r in rows)),"exact_ordered_rsp_equal":read(a/"libFlutter.dylib.rsp.exact-in_newline")==read(b/"libFlutter.dylib.rsp.exact-in_newline"),"baseline_archives_members":{k:v["ordered_members"] for k,v in j(a/"original-link-archives.json").items()},"product_archives_members":{k:v["ordered_members"] for k,v in j(b/"original-link-archives.json").items()},"reuse_policy":"No reuse admitted. Existing headers generated/changed, command differences and ABI may invalidate unchanged command targets; require exact source/header dependency proof before reuse. No old objects compiled or reused."}
    save(out/"product-graph-delta.json",summary);print("ACTUAL_PRODUCT_GRAPH_DELTA",json.dumps({k:v for k,v in summary.items() if not k.endswith("members")}),flush=True)
else:raise ValueError(mode)
