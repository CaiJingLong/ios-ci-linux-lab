#!/usr/bin/env python3
"""Execute only actual GN-generated Linux impellerc reflection actions required by sources."""
import collections,concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,subprocess,sys
build,official,out=map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:])
engine=build.parent.parent/"flutter/impeller"
d=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert d(official)=="6e4c6cccd112489dd25c3e2f3f6768ace08b5dc74389aea7d613aa96d50765b7"
targets=(out/"graphics-targets.txt").read_text().splitlines();assert len(targets)==9
p=engine/"entity/contents/pipelines.h"
# The header itself unconditionally includes the Metal reflection classes.
# Exclude the explicitly OpenGL-only conditional block in this Metal target.
raw=p.read_text()
base=raw.split("#ifdef IMPELLER_ENABLE_OPENGLES",1)[0]
requires=set(re.findall(r'(?m)^#include "impeller/entity/([^"]+\.(?:vert|frag|comp)\.h)"',base))
assert {"advanced_blend.frag.h","porter_duff_blend.vert.h"}<=requires
assert 2<len(requires)<=64
actions=collections.defaultdict(list)
def option(a,name):
    x=[s[len(name)+1:] for s in a if s.startswith(name+"=")]
    assert len(x)==1,(name,x,a)
    return x[0]
for line in (out/"graphics-batch-commands.txt").read_text().splitlines():
    try:a=shlex.split(line)
    except ValueError:continue
    if not a:continue
    if any(s.startswith("--reflection-header=") for s in a):
        h=pathlib.Path(option(a,"--reflection-header"))
        if h.parent.as_posix()!="gen/flutter/impeller/entity":continue
        if "--metal-ios" not in a:continue
        if a not in actions[h.name]:actions[h.name].append(a)
    if "-c" in a and "-o" in a and a[a.index("-o")+1] in targets:
        src=(build/a[a.index("-c")+1]).resolve()
        requires.update(re.findall(r'(?m)^#include "impeller/entity/([^"]+\.(?:vert|frag|comp)\.h)"',src.read_text()))
# All direct includes must be among the exact current action outputs.
actions={k:v for k,v in actions.items() if k in requires}
assert set(actions)==requires and all(len(a)==1 for a in actions.values()),(sorted(requires-set(actions)),{k:len(v) for k,v in actions.items()})
print("ACTUAL_REQUIRED_METAL_REFLECTION_ACTIONS",len(actions),flush=True)
(out/"reflection-required-includes.json").write_text(json.dumps({"source":str(p),"source_sha256":d(p),"headers":sorted(requires)},indent=2)+"\n")
logs=out/"reflection-logs";logs.mkdir(exist_ok=True)
payload=out/"actual-impellerc-output";payload.mkdir(exist_ok=True)
hostpaths=set()
for a in actions.values():
    cmd=a[0]
    assert pathlib.Path(cmd[1]).name=="gn_run_binary.py",cmd
    b=[v for v in cmd if pathlib.Path(v).name=="impellerc"]
    assert len(b)==1
    dest=(build/b[0]).resolve();assert dest.is_relative_to(build) and dest.name=="impellerc"
    hostpaths.add(dest)
assert len(hostpaths)==1
host=next(iter(hostpaths));host.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(official,host);host.chmod(0o755)
assert d(host)==d(official)
def run(name):
    a=actions[name][0]
    assert "--metal-ios" in a and "--define=IMPELLER_TARGET_METAL" in a and "--define=IMPELLER_TARGET_METAL_IOS" in a
    source=(build/option(a,"--input")).resolve();assert source.is_relative_to(engine/"entity/shaders") and source.is_file()
    assert source.name+".h"==name
    outputs={}
    for arg in ("--sl","--spirv","--reflection-json","--reflection-header","--reflection-cc","--depfile"):
        q=(build/option(a,arg)).resolve();assert q.is_relative_to(build/"gen/flutter/impeller/entity")
        q.parent.mkdir(parents=True,exist_ok=True);outputs[arg]=q
    # Exact GN command, unchanged arguments, only exact matching verified
    # Linux host executable materialized in the genuine GN host-tool path.
    r=subprocess.run(a,cwd=build,text=True,capture_output=True,timeout=60)
    (logs/(name+".log")).write_text(r.stdout+r.stderr)
    info={"shader":str(source.relative_to(engine)),"source_sha256":d(source),"command":a,"exit":r.returncode,"files":{}}
    if r.returncode:
        info["error"]=r.stderr[:1500];return info
    assert outputs["--reflection-header"].name==name
    assert b"metal_stdlib" in outputs["--sl"].read_bytes()
    assert outputs["--spirv"].read_bytes()[:4]==b"\x03\x02\x23\x07"
    json.loads(outputs["--reflection-json"].read_text())
    assert outputs["--reflection-header"].stat().st_size>0 and outputs["--reflection-cc"].stat().st_size>0
    for key,q in outputs.items():
        assert q.is_file() and q.stat().st_size>0,(key,q)
        target=payload/q.name;shutil.copyfile(q,target)
        info["files"][key]={"path":str(q.relative_to(build)),"sha256":d(q),"bytes":q.stat().st_size}
    return info
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for f in concurrent.futures.as_completed({pool.submit(run,name):name for name in sorted(actions)}):
        r=f.result();results.append(r);print("REAL_REFLECTION_ACTION",r["shader"],r["exit"],r.get("error",""),flush=True)
results.sort(key=lambda r:r["shader"])
success=sum(r["exit"]==0 for r in results)
(out/"actual-reflection-manifest.json").write_text(json.dumps({"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","official_linux_impellerc_sha256":d(official),"host_binary_materialized":str(host),"expected":len(requires),"verified":success,"actions":results,"actual_apple_metallib":False,"entity_translation_units_compiled":0},indent=2)+"\n")
print("REAL_REFLECTION_ACTIONS_VERIFIED",success,"/",len(requires),flush=True)
assert success==len(requires)
