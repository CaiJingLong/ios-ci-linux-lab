#!/usr/bin/env python3
"""Reuse real generated reflection from exact artifact, no shader/Metal compiler."""
import collections,hashlib,json,pathlib,shlex,shutil,sys
build,prior,out=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:])
engine=build.parent.parent/"flutter/impeller"
d=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((prior/"actual-reflection-manifest.json").read_text())
assert m["engine_source_commit"]=="95122026668d749d712dbdb069255e7385e5029f"
assert m["official_linux_impellerc_sha256"]=="6e4c6cccd112489dd25c3e2f3f6768ace08b5dc74389aea7d613aa96d50765b7"
assert m["verified"]==m["expected"]==61 and not m["actual_apple_metallib"] and m["entity_translation_units_compiled"]==0
assert len(m["actions"])==61
actions=collections.defaultdict(list)
for line in (out/"graphics-batch-commands.txt").read_text().splitlines():
    try:a=shlex.split(line)
    except ValueError:continue
    if "--metal-ios" not in a:continue
    for arg in a:
        if arg.startswith("--reflection-header=gen/flutter/impeller/entity/"):
            h=arg.split("=",1)[1]
            if a not in actions[h]:actions[h].append(a)
verified=[]
for row in m["actions"]:
    assert row["exit"]==0
    source=engine/row["shader"];assert source.is_relative_to(engine/"entity/shaders") and d(source)==row["source_sha256"]
    path=row["files"]["--reflection-header"]["path"]
    assert path in actions and len(actions[path])==1 and actions[path][0]==row["command"],(path,actions.get(path),row["command"])
    for opt,info in row["files"].items():
        p=pathlib.PurePosixPath(info["path"]);assert p.parent.as_posix()=="gen/flutter/impeller/entity"
        src=prior/"actual-impellerc-output"/p.name
        assert d(src)==info["sha256"] and src.stat().st_size==info["bytes"]
        if opt=="--reflection-header":
            dst=build/p;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
            assert d(dst)==info["sha256"];verified.append({"path":str(p),"sha256":d(dst),"source_sha256":row["source_sha256"],"action_equal":True})
assert len(verified)==61 and len({x["path"] for x in verified})==61
(out/"reused-reflection-header-manifest.json").write_text(json.dumps({"artifact_id":18241298655,"zip_sha256":"8f0e77a62ea3804083a9b1cca6dd87cf64b2ed4ad5723ab080e4f77cbab833da","verified_headers":verified,"generated_cc_compiled":0,"actual_metallib":False},indent=2)+"\n")
print("ENTITY_GENUINE_REFLECTION_REUSED",len(verified),"CURRENT_GN_ACTION_EQUAL",len(verified),"METALLIB_CREATED",False,"EXTRA_GENERATED_CC_COMPILED",0,flush=True)
print("ENTITY_GENERATOR_ACTIONS_NOT_REQUIRED_BY_PRIOR_PIPELINES",sorted(set(actions)-{x["path"] for x in verified}),flush=True)
