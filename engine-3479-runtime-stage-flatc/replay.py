#!/usr/bin/env python3
import json,pathlib,hashlib,shlex,subprocess,sys,shutil
checkout,build,plan,out=map(pathlib.Path,sys.argv[1:])
src=checkout/'engine/src'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
commands=[]
for l in (plan/'ninja-commands.txt').read_text().splitlines():
    a=shlex.split(l)
    if len(a)<4 or a[:3]!=['/usr/bin/python3','../../build/gn_run_binary.py','clang_x64/flatc']:continue
    if '-o' not in a or a[a.index('-o')+1]!='gen/flutter/impeller/runtime_stage':continue
    if a[-1] not in ['../../flutter/impeller/runtime_stage/runtime_stage.fbs','../../flutter/impeller/runtime_stage/runtime_stage_types.fbs']:continue
    assert a[3:-3]==['--warnings-as-errors','--cpp','--cpp-std','c++17','--cpp-static-reflection','--gen-object-api','--filename-suffix','_flatbuffers']
    commands.append(a)
assert len(commands)==2 and len(set(a[-1] for a in commands))==2
# types and RuntimeStage schemas can compile independently with exact original command.
results=[]
for a in commands:
    original=(build/a[-1]).resolve();assert original.is_relative_to(src/'flutter/impeller/runtime_stage')
    blob=subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD:'+str(original.relative_to(checkout))],text=True).strip()
    assert blob==subprocess.check_output(['git','hash-object',str(original)],text=True).strip()
    dest=build/a[a.index('-o')+1]/(original.stem+'_flatbuffers.h')
    assert not dest.exists()
    q=subprocess.run(a,cwd=build,text=True,capture_output=True,timeout=90)
    assert q.returncode==0,(q.stdout,q.stderr)
    assert dest.is_file() and dest.stat().st_size>1000 and b'FLATBUFFERS_VERSION_MAJOR' in dest.read_bytes()
    copy=out/'generated'/dest.relative_to(build);copy.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,copy)
    results.append({'schema':str(original.relative_to(checkout)),'schema_git_blob':blob,'schema_sha256':sha(original),'historical_command':a,'actual_command':a,'output_path':str(copy.relative_to(out)),'output_sha256':sha(copy),'output_bytes':copy.stat().st_size,'exit':q.returncode,'log':q.stdout+q.stderr})
    print('EXACT_OLD_RUNTIME_STAGE_HEADER',copy,sha(copy),flush=True)
tool=build/'clang_x64/flatc';copy=out/'host-flatc';shutil.copyfile(tool,copy)
summary={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','graph_artifact_id':18380045030,'graph_artifact_sha256':'5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e','flatbuffers_deps_pin':'067bfdbde9b10c1beb5d6b02d67ae9db8b96f736','host_build_profile':'upstream source-build CMake, not historical GN host compilation','tool_sha256':sha(copy),'tool_bytes':copy.stat().st_size,'generated_count':len(results),'generators':results,'gn_regenerated':False,'device_binary_generated':False}
(out/'flatc-runtime-stage-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
assert copy.stat().st_size<20_000_000
print(json.dumps(summary),flush=True)
