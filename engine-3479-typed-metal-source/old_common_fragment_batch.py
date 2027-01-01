#!/usr/bin/env python3
"""Regenerate all common old fragment byte inputs, not name-based AIR copying."""
import pathlib,os,sys,json,re,hashlib,struct,subprocess
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'engine-3503-compute-native'))
from raw_air_types import pointer_layout,source_shape
t=pathlib.Path(os.environ['RUNNER_TEMP']);o=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'lab-output/old-common-fragments'
base=pathlib.Path(__file__).resolve().parent
src={r['entrypoint']:r for r in json.loads((t/'old/shader-results.json').read_text())}
stock={f['name']:f for g in json.loads((base/'old-stock-metal-profile.json').read_text())['groups'] for f in g['functions']}
oldlayouts=json.loads((base/'old-spirv-buffer-layouts.json').read_text())['entries']
compare={r['entry']:r for r in json.loads((base/'cross-version-shader-source-inventory.json').read_text())['rows']}
prior={r['entry']:r for r in json.loads((t/'current/summary.json').read_text())['results']}
rep=json.loads((t/'oldrep/old-candidate-manifest.json').read_text())['rows']
repfr={r['entry']:r for r in rep if r['source_method']=='genuine-old-fragment-generation'}
new={}
for folder in ['currentTyped','currentFramebuffer']:
    for r in json.loads((t/folder/'candidate-manifest.json').read_text())['rows']:new[r['entry']]=r['air_sha256']
for r in json.loads((t/'currentModern/modern-typed-proof.json').read_text())['entries']:new[r['entry']]=r['new_air_sha256']
sha=lambda b:hashlib.sha256(b).hexdigest()
nine54={'advanced_blend.frag','vertices_uber_1.frag','vertices_uber_2.frag'}
nine51={'texture_downsample.frag','gaussian.frag','texture_downsample_bounded.frag','texture_downsample_gles.frag','yuv_to_rgb_filter.frag','color_matrix_color_filter.frag'}
def tags_at(b,pos,limit):
    tags={}
    while pos+4<=limit:
        tag=b[pos:pos+4];pos+=4
        if tag==b'ENDT':return tags,pos
        assert pos+2<=limit;n=struct.unpack_from('<H',b,pos)[0];pos+=2;assert pos+n<=limit
        tags[tag.decode()]=b[pos:pos+n];pos+=n
    raise AssertionError('missing ENDT')
def mtlb(b,entry):
    platform,major,minor=struct.unpack_from('<3H',b,4);ftype,osmark=b[10:12];osv=struct.unpack_from('<2H',b,12)
    total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from('<9Q',b,16)
    assert platform==1 and [major,minor]==[2,2] and osmark==0 and list(osv)==[0,0]
    assert struct.unpack_from('<I',b,fo)[0]==1
    n=struct.unpack_from('<I',b,fo+4)[0];ft,_=tags_at(b,fo+8,fo+4+n)
    assert ft['NAME'].rstrip(b'\0').decode()==entry and ft['TYPE'][0]==stock[entry]['type'] and list(struct.unpack('<4H',ft['VERS']))==stock[entry]['version_air_msl']
    ppos=po+struct.unpack('<3Q',ft['OFFT'])[0];plen=struct.unpack_from('<I',b,ppos)[0];pt,_=tags_at(b,ppos+4,min(qo,ppos+4+plen))
    public={k:v.hex() for k,v in pt.items() if k in ('VATT','VATY','CNST')};assert public==stock[entry]['public_tags'],(entry,public,stock[entry]['public_tags'])
    air=b[bo:bo+bs];assert sha(air)==ft['HASH'].hex()
    return air,public
def dynamic_shape(layout,msl,metadata):
    m=layout['members'][0];a=m['layout'];assert m['name']=='colors' and m['offset']==0 and a['kind']=='runtime-array' and a['stride']==32
    elem=a['item'];assert elem['size']==32 and elem['align']==16
    assert re.search(r'struct ColorData\s*\{\s*ColorPoint colors\[1\];\s*\};',msl)
    q=re.search(r'char _m0_final_padding\[(\d+)\]',msl);assert q;pad=int(q.group(1))
    assert pad in (8,12)
    last=elem['members'][-1];off=last['offset']+last['layout']['size'];assert off+pad==32
    assert f'i32 {off}, i32 1, i32 {pad}, !"char", !"_m0_final_padding"' in metadata
    p=source_shape(elem);p['members'].append(dict(offset=off,layout=dict(kind='array',size=pad,align=1,count=pad,stride=1,item=dict(kind='int8',size=1,align=1))))
    return dict(kind='struct',size=32,align=16,members=[dict(offset=0,layout=dict(kind='array',size=32,align=16,count=1,stride=32,item=p))])
def verify_air(air,entry,n,oldmsl):
    off,nbytes=struct.unpack_from('<2I',air,8);bc=t/(n+'.bc');bc.write_bytes(air[off:off+nbytes])
    ir=subprocess.check_output([os.environ['AIR_DIS'],str(bc),'-o','-'],text=True)
    (o/(n+'.ll')).write_text(ir)
    nodes={int(m.group(1)):m.group(2) for m in re.finditer(r'^!(\d+) = (!\{.*\})$',ir,re.M)}
    def expand(v,depth=0):
        assert depth<15
        return re.sub(r'(?<=[, {])!(\d+)(?=[,}])',lambda m:expand(nodes[int(m.group(1))],depth+1),v)
    stage=sorted(expand(v) for v in nodes.values() if any('!"air.'+k+'"' in v for k in ('vertex_input','vertex_output','position','buffer','render_target','fragment_input','texture','sampler')))
    flags=sorted(expand(v) for v in nodes.values() if '!"wchar_size"' in v or '!"air.compile.' in v)
    profile=[l for l in ir.splitlines() if l.startswith(('target triple','target datalayout'))]
    assert stage==stock[entry]['stage_binding_metadata'],(entry,'stage metadata differs',set(stage)^set(stock[entry]['stage_binding_metadata']))
    assert flags==sorted(stock[entry]['compiler_flags']) and profile==stock[entry]['profile']
    # Compare function constant metadata, when present, using fully expanded actual metadata.
    constant=re.search(r'^!air.function_constants = (!\{.*\})$',ir,re.M)
    fc=expand(constant.group(1)) if constant else None
    assert fc==stock[entry]['function_constants'],(entry,fc,stock[entry]['function_constants'])
    verified=[]
    for v in stage:
        if not re.match(r'!\{i32 \d+, !"air.buffer"',v):continue
        arg=int(re.match(r'!\{i32 (\d+)',v).group(1));name=re.search(r'!"air.arg_type_name", !"([^"]+)"',v).group(1)
        size=int(re.search(r'!"air.arg_type_size", i32 (\d+)',v).group(1));align=int(re.search(r'!"air.arg_type_align_size", i32 (\d+)',v).group(1));slot=int(re.search(r'!"air.location_index", i32 (\d+)',v).group(1))
        old=oldlayouts[entry][name]['layout']
        if name=='ColorData':expected=dynamic_shape(old,oldmsl,v);space=1
        else:expected=source_shape(old);space=2
        assert expected['size']==size and expected['align']==align
        layout=pointer_layout(air,entry,arg)
        assert layout['address_space']==space and layout['pointee']==expected,(entry,name,layout,expected)
        verified.append(dict(arg=arg,slot=slot,name=name,size=size,align=align,address_space=space,raw_type=layout['raw_type'],actual_layout=layout['pointee']))
    return verified

def variant(raw,entry,n,oldmsl):
    w=list(struct.unpack('<%dI'%(len(raw)//4),raw));i=5;ops=[]
    while i<len(w):
        cnt=w[i]>>16;op=w[i]&65535;ops.append((i,op,w[i:i+cnt]));i+=cnt
    dead=set();removed=[];changes=[];proof={}
    special=n in ('conical_gradient_uniform_fill_strip_radial.frag','conical_gradient_fill_strip_radial.frag')
    if special:
        wanted={'stop_pairs_info','colors_info'} if 'uniform' in n else {'texture_sampler','frag_info'}
        if 'uniform' in n:assert '[[buffer(1)]]' not in oldmsl and '[[buffer(2)]]' not in oldmsl
        else:assert 'out.frag_color = float4(0.0);' in oldmsl and '[[buffer(' not in oldmsl and '[[texture(' not in oldmsl
        for i,op,a in ops:
            if op==5 and struct.pack('<%dI'%(len(a)-2),*a[2:]).split(b'\0')[0].decode() in wanted:dead.add(a[1])
        assert len(dead)==2
        # Raw-ID disassembly independently proves all unused resource IDs never enter executable body.
        f=t/(n+'.before.spv');f.write_bytes(raw)
        asm=subprocess.check_output(['spirv-dis','--raw-id',f],text=True)
        body=asm[asm.index(' = OpFunction '):]
        assert not any(re.search(r'%'+str(i)+r'\b',body) for i in dead)
        for d in dead:
            lines=[l for l in asm.splitlines() if re.search(r'%'+str(d)+r'\b',l) and re.match(r'^\s*(?:Op|%\d+ = Op)',l)]
            assert all(any(op in l for op in ('OpName','OpDecorate','OpVariable')) for l in lines),(n,d,lines)
        proof['old_body_disassembly_sha256']=sha(body.encode())
    out=w[:5]
    for i,op,a in ops:
        if special and ((op in (5,71) and a[1] in dead) or (op==59 and a[2] in dead)):
            removed.append(dict(word=i,opcode=op,exact_words=a));continue
        if op==16 and len(a)==3 and a[2]==8:a=a[:];a[2]=7;changes.append(i+2)
        out+=a
    assert len(changes)<=1
    b=struct.pack('<%dI'%len(out),*out)
    if special:
        assert len(removed) in (8,9)
        f=t/(n+'.after.spv');f.write_bytes(b)
        asm=subprocess.check_output(['spirv-dis','--raw-id',f],text=True)
        assert sha(asm[asm.index(' = OpFunction '):].encode())==proof['old_body_disassembly_sha256']
        proof['all_old_executable_disassembly_identical']=True
    else:assert not removed
    proof.update(origin_mode_word_offsets=changes,removed_dead_declarations=removed)
    return b,proof

rows=[];blocked=[]
o.mkdir(parents=True,exist_ok=True)
targets=[r for r in src.values() if r['shader_stage']=='fragment' and r['entrypoint'] in prior]
assert len(targets)==47
for r in targets:
    entry=r['entrypoint'];n=pathlib.Path(r['outputs']['spirv']['path']).name.removesuffix('.spirv')
    try:
        raw=(t/'old'/r['outputs']['spirv']['path']).read_bytes();assert sha(raw)==r['outputs']['spirv']['sha256']
        refl=(t/'old'/r['outputs']['reflection-json']['path']).read_bytes();msl=(t/'old'/r['outputs']['sl']['path']).read_bytes()
        assert sha(refl)==r['outputs']['reflection-json']['sha256'] and sha(msl)==r['outputs']['sl']['sha256']
        j=json.loads(refl);oldmsl=msl.decode()
        if entry in repfr:
            q=repfr[entry];b=(t/'oldrep'/q['metallib_filename']).read_bytes();assert sha(b)==q['metallib_sha256']
            dest=o/(n+'.metallib');dest.write_bytes(b);used=q['used_spirv_sha256'];method='old-representative-retained';proof={'previous_actual_old_generation':True}
        else:
            v,proof=variant(raw,entry,n,oldmsl);used=sha(v)
            rfile=t/(n+'.raw.spv');rfile.write_bytes(raw);subprocess.run(['spirv-val',rfile],check=True)
            vf=t/(n+'.typed.spv');vf.write_bytes(v);subprocess.run(['spirv-val',vf],check=True)
            args=[]
            for x in j['buffers']:
                if x['ext_res_0']!=4294967295:args+=['--buffer',f"{x['descriptor_set']}:{x['binding']}:{x['ext_res_0']}"]
            for x in j['sampled_images']:
                if x['ext_res_0']!=4294967295:args+=['--texture',f"{x['descriptor_set']}:{x['binding']}:{x['ext_res_0']}"]
            if entry!='imp_uber_sdf_fragment_main':
                assert args==prior[entry]['bindings'],(entry,args,prior[entry]['bindings'])
            if r['group']=='shaders/framebuffer_blend.metallib':fam='framebuffer'
            elif n in nine51:fam='family51'
            elif n in nine54:fam='family54'
            else:fam='entity'
            dest=o/(n+'.metallib')
            cmd=[str(t/('old-gen-'+fam)/'spirv2air_cli'),str(vf),str(dest),'--platform','ios','--min-os','11','--entry-point',entry,'--direct-bindings','--legacy-ios11-msl12','--native-varying-names',*args]
            q=subprocess.run(cmd,capture_output=True,text=True,timeout=30);(o/(n+'.generate.log')).write_text(q.stdout+q.stderr);assert q.returncode==0,q.stdout+q.stderr
            b=dest.read_bytes();subprocess.run(cmd,check=True);assert b==dest.read_bytes()
            method='actual-old-spv-regeneration-'+fam
        air,tags=mtlb(b,entry);typed=verify_air(air,entry,n,oldmsl)
        (o/(n+'.air')).write_bytes(air)
        # Exact actual original historical input order (not guessed order).
        groups=json.loads((t/'old/original-groups.json').read_text());order=groups[r['group']]['members'].index(r['outputs']['sl']['path'].removeprefix('generated/'))
        row=dict(shader=n,entry=entry,group=r['group'],order=order,stage=1,source_method=method,source_sha256=r['sha256'],original_spirv_sha256=sha(raw),used_spirv_sha256=used,variant_proof=proof,msl_sha256=sha(msl),reflection_sha256=sha(refl),stock_air_sha256=stock[entry]['air_sha256'],air_filename=n+'.air',air_sha256=sha(air),metallib_filename=n+'.metallib',metallib_sha256=sha(b),raw_typed_layouts=typed,public_tags=tags,exact_old_stock_stage_metadata=True,exact_old_stock_profile=True,current_corrected_air_sha256=new[entry],identical_current_air_after_actual_old_generation=sha(air)==new[entry],Apple_GPU_verified=False)
        rows.append(row);print('OLD_FRAG_PASS',entry,method,row['identical_current_air_after_actual_old_generation'],flush=True)
    except Exception as e:
        blocked.append(dict(shader=n,entry=entry,error=repr(e)));print('OLD_FRAG_BLOCKED',entry,repr(e),flush=True)
        for ext in ('air','metallib','ll'):(o/(n+'.'+ext)).unlink(missing_ok=True)
(o/'old-common-fragment-manifest.json').write_text(json.dumps(dict(rows=rows,blocked=blocked,old_production_common_fragment_count=47,old_line_pair_excluded=True,whole_group=False,Apple_GPU_verified=False),indent=2)+'\n')
print('OLD_FRAGMENT_BATCH',len(rows),len(blocked),flush=True)
if not rows:sys.exit(1)
