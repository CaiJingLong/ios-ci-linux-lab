#!/usr/bin/env python3
"""Reuse byte-verified generated reflection C++ and headers from real GN actions."""
import collections,hashlib,json,pathlib,shlex,shutil,sys
build,prior,new,out=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:])
engine=build.parent.parent/"flutter/impeller"
d=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pinnings=[(prior,61,18241298655),(new,2,18240864862)]
actions=collections.defaultdict(list)
for line in (out/"graphics-batch-commands.txt").read_text().splitlines():
    try:a=shlex.split(line)
    except ValueError:continue
    if "--metal-ios" not in a:continue
    for arg in a:
        if arg.startswith("--reflection-header=gen/flutter/impeller/entity/"):
            h=arg.split("=",1)[1]
            if a not in actions[h]:actions[h].append(a)
selected=json.loads((out/"coverage-evidence.json").read_text())
selected_sources={pathlib.PurePosixPath(r["source"]).as_posix().removeprefix("./") for r in selected}
verified=[];available=set();selected_matched=set()
for folder,count,aid in pinnings:
    m=json.loads((folder/"actual-reflection-manifest.json").read_text())
    assert m["engine_source_commit"]=="95122026668d749d712dbdb069255e7385e5029f"
    assert m["official_linux_impellerc_sha256"]=="6e4c6cccd112489dd25c3e2f3f6768ace08b5dc74389aea7d613aa96d50765b7"
    assert m["verified"]==m["expected"]==count and not m["actual_apple_metallib"] and m["entity_translation_units_compiled"]==0
    assert len(m["actions"])==count
    for row in m["actions"]:
        assert row["exit"]==0
        source=engine/row["shader"];assert source.is_relative_to(engine/"entity/shaders") and d(source)==row["source_sha256"]
        h=row["files"]["--reflection-header"]["path"]
        cpp=row["files"]["--reflection-cc"]["path"]
        assert cpp not in available;available.add(cpp)
        matched=h in actions
        if matched:assert len(actions[h])==1 and actions[h][0]==row["command"],(h,actions[h],row["command"])
        if cpp in selected_sources:
            assert matched;selected_matched.add(cpp)
        for opt,info in row["files"].items():
            p=pathlib.PurePosixPath(info["path"]);assert p.parent.as_posix()=="gen/flutter/impeller/entity"
            src=folder/"actual-impellerc-output"/p.name
            assert d(src)==info["sha256"] and src.stat().st_size==info["bytes"]
            if opt=="--reflection-header" or (opt=="--reflection-cc" and cpp in selected_sources):
                dst=build/p;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
                assert d(dst)==info["sha256"]
                verified.append({"path":str(p),"sha256":d(dst),"source_sha256":row["source_sha256"],"action_equal":matched,"source_artifact_id":aid,"selected_cc":opt=="--reflection-cc"})
assert len(available)==63 and selected_matched==selected_sources
assert sum(r["selected_cc"] for r in verified)==len(selected_sources)
(out/"generated-source-provenance.json").write_text(json.dumps({"inputs":[{"artifact_id":aid,"count":count} for _,count,aid in pinnings],"verified_files":verified,"selected_generated_cc":len(selected_sources),"generated_new_shader_sources":0,"actual_metallib":False},indent=2)+"\n")
print("GENUINE_GENERATED_REFLECTION_SOURCE_REUSE",len(selected_sources),"HEADERS",sum(not x["selected_cc"] for x in verified),"ACTUAL_GN_ACTION_EQUAL",len(selected_matched),"METALLIB",False,flush=True)
print("GENUINE_GENERATED_REFLECTION_INPUTS_WITHOUT_CURRENT_ACTION",sorted(available-selected_sources),flush=True)
