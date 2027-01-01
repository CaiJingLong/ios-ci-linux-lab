#!/usr/bin/env python3
"""Restore only generated headers proved by the exact older source actions."""
import pathlib,json,zipfile,hashlib,sys,subprocess,shlex
build,out,msl,flat,plan,checkout=map(pathlib.Path,sys.argv[1:])
h=lambda b:hashlib.sha256(b).hexdigest()
assert msl.stat().st_size==686335 and h(msl.read_bytes())=='095f8916b6df9979df5f238c8402573daa7557f642fb0edaf6654643c1d85aba'
assert flat.stat().st_size==1645903 and h(flat.read_bytes())=='1e54900e4c22825e8ece99281d8f19f422f991366a76ef5fe19fd18ea9160b27'
receipt=[]
def restore(z,path,digest,size,artifact):
    assert path.startswith('generated/gen/flutter/impeller/') and path.endswith('.h')
    relative=path.removeprefix('generated/')
    dest=build/relative
    assert dest.resolve().is_relative_to(build/'gen/flutter/impeller') and not dest.exists()
    b=z.read(path);assert h(b)==digest and len(b)==size and b
    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
    receipt.append({'artifact_id':artifact,'generated_path':relative,'sha256':digest,'bytes':size})
with zipfile.ZipFile(msl) as z:
    assert z.testzip() is None
    s=json.loads(z.read('shader-summary.json'))
    assert s['engine']=='89c39edfdfae2949f6806e4a315c0c08522238b7' and s['graph_artifact_id']==18380045030 and s['counts']=={'pass':68}
    rows=json.loads(z.read('shader-results.json'));assert len(rows)==68 and len(set(x['entrypoint'] for x in rows))==68
    for x in rows:
        assert x['status']=='pass' and x['historical_command']==x['actual_command']
        p=x['outputs']['reflection-header'];restore(z,p['path'],p['sha256'],p['bytes'],18379513942)
with zipfile.ZipFile(flat) as z:
    assert z.testzip() is None
    s=json.loads(z.read('flatc-runtime-stage-summary.json'))
    assert s['engine']=='89c39edfdfae2949f6806e4a315c0c08522238b7' and s['graph_artifact_id']==18380045030 and s['flatbuffers_deps_pin']=='067bfdbde9b10c1beb5d6b02d67ae9db8b96f736'
    assert s['generated_count']==2 and 'PASS' in z.read('header-consumer.txt').decode()
    rows=s['generators'];assert len(rows)==2
    for x in rows:
        assert x['exit']==0 and x['historical_command']==x['actual_command']
        restore(z,x['output_path'],x['output_sha256'],x['output_bytes'],18380371683)
assert len(receipt)==70
# Original runtime graph has a third actual shader_bundle flatc order-only input.
# Reuse exact older source-built ELF tool from prior verified artifact; execute
# the original third action unchanged, not a stub or newer generated header.
with zipfile.ZipFile(flat) as z:
    s=json.loads(z.read('flatc-runtime-stage-summary.json'))
    tool=z.read('host-flatc')
    assert len(tool)==s['tool_bytes']==4252080 and h(tool)==s['tool_sha256']=='de1746c666a6c0136e0672fa38459f8498a5bc092c225f491326d3ec070c2af6'
    dest=build/'clang_x64/flatc';dest.parent.mkdir(exist_ok=True);dest.write_bytes(tool);dest.chmod(0o755)
action=[shlex.split(l) for l in (plan/'ninja-commands.txt').read_text().splitlines() if 'shader_bundle.fbs' in l and '-o gen/flutter/impeller/shader_bundle ' in l]
assert len(action)==1
a=action[0]
assert a==['/usr/bin/python3','../../build/gn_run_binary.py','clang_x64/flatc','--warnings-as-errors','--cpp','--cpp-std','c++17','--cpp-static-reflection','--gen-object-api','--filename-suffix','_flatbuffers','-o','gen/flutter/impeller/shader_bundle','../../flutter/impeller/shader_bundle/shader_bundle.fbs']
source=(build/a[-1]).resolve()
gitblob=subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD:'+str(source.relative_to(checkout))],text=True).strip()
assert gitblob==subprocess.check_output(['git','hash-object',str(source)],text=True).strip()
q=subprocess.run(a,cwd=build,text=True,capture_output=True,timeout=120)
assert q.returncode==0,q.stderr
target='gen/flutter/impeller/shader_bundle/shader_bundle_flatbuffers.h';p=build/target
data=p.read_bytes();assert data
ret=out/'new-generated'/target;ret.parent.mkdir(parents=True,exist_ok=True);ret.write_bytes(data)
receipt.append({'tool_artifact_id':18380371683,'generated_path':target,'sha256':h(data),'bytes':len(data),'historical_command':a,'actual_command':a,'schema_git_blob':gitblob,'schema_sha256':h(source.read_bytes()),'retained_member':str(ret.relative_to(out))})
(out/'generated-inputs.json').write_text(json.dumps({'inputs':receipt,'materials':'68 exact older reflection headers + 2 retained runtime-stage FlatBuffers + 1 actual shader_bundle GN action from exact prior host flatc. No copied MTLB/embed header, no synthetic header.'},indent=2)+'\n')
