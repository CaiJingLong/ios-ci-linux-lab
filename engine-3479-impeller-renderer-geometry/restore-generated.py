#!/usr/bin/env python3
"""Restore only generated headers proved by the exact older source actions."""
import pathlib,json,zipfile,hashlib,sys
build,out,msl,flat=map(pathlib.Path,sys.argv[1:])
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
(out/'generated-inputs.json').write_text(json.dumps({'inputs':receipt,'materials':'68 exact reflection headers + 2 exact runtime-stage FlatBuffers headers. No copied MTLB/embed header, no synthetic header, no generated source compiled in this group.'},indent=2)+'\n')
