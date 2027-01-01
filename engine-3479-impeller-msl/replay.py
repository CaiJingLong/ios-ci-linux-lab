#!/usr/bin/env python3
"""Replay every historical Metal-iOS shader generation action, never metal_library.py."""
import collections,concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys
checkout,build,plan,out=map(pathlib.Path,sys.argv[1:])
src=checkout/'engine/src'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
historical='/home/runner/work/_temp/engine-3479-pure-linux'
work=str(src.parents[2])
assert src.parents[2]/'source/engine/src'==src
assert sha(build/'clang_x64/impellerc')=='625c230bd1ab2adbecb0c7f1ee6ad6829f3affe498d5c4edb24cce88d450d629'
lines=[shlex.split(l) for l in (plan/'ninja-commands.txt').read_text().splitlines()]
opts=('depfile','sl','spirv','reflection-json','reflection-header','reflection-cc')
def option(a,k):
    xs=[x.split('=',1)[1] for x in a if x.startswith('--'+k+'=')]
    assert len(xs)==1,(k,xs)
    return xs[0]
jobs={}
for a in lines:
    if '--metal-ios' not in a or 'clang_x64/impellerc' not in a:continue
    assert a[:3]==['/usr/bin/python3','../../build/gn_run_binary.py','clang_x64/impellerc']
    assert '--define=IMPELLER_TARGET_METAL' in a and '--define=IMPELLER_TARGET_METAL_IOS' in a
    assert '--entry-point-prefix=imp_' in a
    metal=option(a,'sl')
    assert metal not in jobs and metal.startswith('gen/flutter/impeller/') and metal.endswith('.metal')
    jobs[metal]=a
assert len(jobs)==68
groups={}
for a in lines:
    if len(a)<2 or a[1]!='../../flutter/impeller/tools/metal_library.py':continue
    group=a[a.index('--output')+1]
    members=[a[i+1] for i,x in enumerate(a) if x=='--source']
    assert group not in groups and members and len(members)==len(set(members))
    groups[group]={'historical_metal_library_command_unexecuted':a,'members':members}
assert {g:len(x['members']) for g,x in groups.items()}=={'shaders/entity.metallib':59,'shaders/framebuffer_blend.metallib':2,'shaders/modern.metallib':4,'shaders/compute.metallib':3}
by_metal={p:g for g,x in groups.items() for p in x['members']}
assert len(by_metal)==68 and set(by_metal)==set(jobs)
(out/'original-groups.json').write_text(json.dumps(groups,indent=2)+'\n')
def source_meta(p):
    assert p.is_relative_to(src/'flutter/impeller') and p.is_file()
    rel=p.relative_to(checkout)
    blob=subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD:'+str(rel)],text=True).strip()
    assert blob==subprocess.check_output(['git','hash-object',str(p)],text=True).strip()
    return {'source':str(rel),'git_blob':blob,'sha256':sha(p)}
def entries(p):
    b=p.read_bytes()
    assert len(b)>=20 and len(b)%4==0
    words=struct.unpack('<'+'I'*(len(b)//4),b)
    assert words[0]==0x07230203 and words[3]>0
    result=[];off=5
    while off<len(words):
        size,op=words[off]>>16,words[off]&0xffff
        assert size and off+size<=len(words)
        if op==15:
            assert size>=4
            name=struct.pack('<'+'I'*(size-3),*words[off+3:off+size]).split(b'\0',1)[0].decode()
            result.append({'execution_model':words[off+1],'name':name})
        off+=size
    assert off==len(words) and len(result)==1,result
    return result
def verify_one(metal):
    a=jobs[metal]
    mapped=[v.replace(historical,work) for v in a]
    assert [v.replace(work,historical) for v in mapped]==a
    original=(build/option(mapped,'input')).resolve()
    r={'historical_command':a,'actual_command':mapped,'path_only_rebase':True,'group':by_metal[metal],**source_meta(original)}
    stage={'.vert':'vertex','.frag':'fragment','.comp':'compute'}[original.suffix]
    model={'vertex':0,'fragment':4,'compute':5}[stage]
    assert option(mapped,'metal-version')==('2.4' if stage=='compute' else '1.2')
    outs={k:build/option(mapped,k) for k in opts}
    for p in outs.values():
        assert p.resolve().is_relative_to(build/'gen/flutter/impeller')
        p.parent.mkdir(parents=True,exist_ok=True)
        assert not p.exists()
    try:
        q=subprocess.run(mapped,cwd=build,text=True,capture_output=True,timeout=120)
        r['status']='compiler-failure';r['exit']=q.returncode;r['log']=q.stdout+q.stderr
    except subprocess.TimeoutExpired:
        r['status']='timeout';r['exit']=124;return r
    if q.returncode:return r
    try:
        assert all(p.is_file() and p.stat().st_size>0 for p in outs.values())
        reflection=json.loads(outs['reflection-json'].read_text())
        assert reflection['shader_stage']==stage
        name=reflection['entrypoint']
        assert name and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',name)
        msl=outs['sl'].read_text()
        assert 'metal_stdlib' in msl and re.search(r'\b'+re.escape(name)+r'\s*\(',msl)
        sp=entries(outs['spirv']);assert sp[0]['execution_model']==model,(sp,stage)
        r.update({'status':'pass','shader_stage':stage,'entrypoint':name,'spirv_entrypoints':sp,'workgroup_size':[reflection.get('workgroup_size_'+axis) for axis in 'xyz'],'outputs':{}})
        for k,p in outs.items():
            dest=out/'generated'/p.relative_to(build)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,dest)
            r['outputs'][k]={'path':str(dest.relative_to(out)),'sha256':sha(dest),'bytes':dest.stat().st_size}
        print('EXACT_OLDER_MSL_PASS',metal,name,flush=True)
    except Exception as e:
        r['status']='verification-failure';r['error']=repr(e)
    return r
# Validate an actual representative from each original GN bundle first.
representatives=[]
for group in groups:
    members=groups[group]['members']
    pref={'shaders/entity.metallib':'solid_fill.vert.metal','shaders/framebuffer_blend.metallib':'framebuffer_blend.frag.metal','shaders/modern.metallib':'linear_gradient_ssbo_fill.frag.metal','shaders/compute.metallib':'prefix_sum_test.comp.metal'}[group]
    matches=[p for p in members if p.endswith('/'+pref)];assert len(matches)==1
    representatives+=matches
results=[]
def save():
    (out/'shader-results.json').write_text(json.dumps(results,indent=2)+'\n')
    counts=collections.Counter(r['status'] for r in results)
    passed=[r for r in results if r['status']=='pass']
    summary={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','graph_artifact_id':18380045030,'graph_artifact_sha256':'5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e','official_linux_host_archive_sha256':'2b67cca37fd5b99ed15d2f0b831c7d62478ff77895f40f47ca864b14c6d421f6','host_impellerc_sha256':sha(build/'clang_x64/impellerc'),'original_action_count':68,'production_action_count':65,'compute_test_action_count':3,'counts':dict(counts),'passed_groups':dict(collections.Counter(r['group'] for r in passed)),'passed_stages':dict(collections.Counter(r['shader_stage'] for r in passed)),'unique_entrypoints':len(set(r['entrypoint'] for r in passed)),'gn_regenerated':False,'metal_library_execution':False,'actual_mtlb_generated':False,'gpu_runtime_verified':False}
    (out/'shader-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('OLDER_EXACT_MSL',json.dumps(summary),flush=True)
    return summary
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results.extend(pool.map(verify_one,representatives))
save()
assert all(r['status']=='pass' for r in results),results
# Negative control: a separate synthetic invalid source, not an original engine shader.
bad=build/'negative-impeller.frag';bad.write_text('#version 450\nvoid main() { syntax deliberately broken; }\n')
bad_dir=build/'negative';bad_dir.mkdir()
rep=jobs[representatives[0]]
negative=[x for x in rep if not x.startswith(('--input=','--depfile=','--sl=','--spirv=','--reflection-json=','--reflection-header=','--reflection-cc='))]
negative+=[f'--input={bad}',f'--depfile={bad_dir}/broken.d',f'--sl={bad_dir}/broken.metal',f'--spirv={bad_dir}/broken.spirv',f'--reflection-json={bad_dir}/broken.json',f'--reflection-header={bad_dir}/broken.h',f'--reflection-cc={bad_dir}/broken.cc']
q=subprocess.run(negative,cwd=build,capture_output=True,text=True,timeout=40)
(out/'negative-control.json').write_text(json.dumps({'command':negative,'exit':q.returncode,'log':q.stdout+q.stderr},indent=2)+'\n')
assert q.returncode!=0 and not (bad_dir/'broken.metal').exists() and re.search(r'syntax|unexpected|undeclared|ERROR:',q.stdout+q.stderr,re.I)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results.extend(pool.map(verify_one,[p for p in jobs if p not in representatives]))
summary=save()
assert len(results)==68 and all(r['status']=='pass' for r in results)
assert summary['unique_entrypoints']==68
assert sum(p.stat().st_size for p in (out/'generated').rglob('*') if p.is_file())<30_000_000
