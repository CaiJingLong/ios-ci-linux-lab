#!/usr/bin/env python3
import json,os,pathlib,re,struct,subprocess,hashlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'engine-3503-compute-native'))
from raw_air_types import pointer_layout,source_shape
from old_line_position_variant import adapt,decode,encode
t=pathlib.Path(os.environ['RUNNER_TEMP']);o=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'lab-output/old-line'
base=pathlib.Path(__file__).resolve().parent
src={r['entrypoint']:r for r in json.loads((t/'old/shader-results.json').read_text())}
stock={f['name']:f for g in json.loads((base/'old-stock-metal-profile.json').read_text())['groups'] for f in g['functions']}
oldlayouts=json.loads((base/'old-spirv-buffer-layouts.json').read_text())['entries']
sha=lambda b:hashlib.sha256(b).hexdigest()
def tags_at(b,pos,limit):
    tags={}
    while pos+4<=limit:
        tag=b[pos:pos+4];pos+=4
        if tag==b'ENDT':return tags,pos
        assert pos+2<=limit;n=struct.unpack_from('<H',b,pos)[0];pos+=2;assert pos+n<=limit
        tags[tag.decode()]=b[pos:pos+n];pos+=n
    raise AssertionError('missing ENDT')
def inspect_mtlb(b,entry):
    platform,major,minor=struct.unpack_from('<3H',b,4);ftype,osmark=b[10:12];osv=struct.unpack_from('<2H',b,12)
    total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from('<9Q',b,16)
    assert structural_profile(platform,major,minor,osmark,osv)
    assert struct.unpack_from('<I',b,fo)[0]==1
    n=struct.unpack_from('<I',b,fo+4)[0];ft,_=tags_at(b,fo+8,fo+4+n)
    assert ft['NAME'].rstrip(b'\0').decode()==entry
    assert ft['TYPE'][0]==stock[entry]['type'] and list(struct.unpack('<4H',ft['VERS']))==stock[entry]['version_air_msl']
    ppos=po+struct.unpack('<3Q',ft['OFFT'])[0];plen=struct.unpack_from('<I',b,ppos)[0];pt,_=tags_at(b,ppos+4,min(qo,ppos+4+plen))
    public={k:v.hex() for k,v in pt.items() if k in ('VATT','VATY','CNST')};assert public==stock[entry]['public_tags'],(entry,public,stock[entry]['public_tags'])
    air=b[bo:bo+bs];assert sha(air)==ft['HASH'].hex()
    return air,public
def structural_profile(platform,major,minor,osmark,osv):return platform==1 and [major,minor]==[2,2] and osmark==0 and list(osv)==[0,0]
def verify_air(air,entry,n):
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
    verified=[]
    for v in stage:
        if not re.match(r'!\{i32 \d+, !"air.buffer"',v):continue
        arg=int(re.match(r'!\{i32 (\d+)',v).group(1))
        name=re.search(r'!"air.arg_type_name", !"([^"]+)"',v).group(1)
        size=int(re.search(r'!"air.arg_type_size", i32 (\d+)',v).group(1))
        align=int(re.search(r'!"air.arg_type_align_size", i32 (\d+)',v).group(1))
        slot=int(re.search(r'!"air.location_index", i32 (\d+)',v).group(1))
        old=oldlayouts[entry][name]['layout'];expected=source_shape(old)
        assert expected['size']==size and expected['align']==align
        layout=pointer_layout(air,entry,arg)
        assert layout['address_space']==2 and layout['pointee']==expected,(entry,name,layout,expected)
        verified.append(dict(arg=arg,slot=slot,name=name,size=size,align=align,raw_type=layout['raw_type'],actual_layout=layout['pointee']))
    return verified
def normalize_old_fragment(raw,entry):
    w=list(struct.unpack('<%dI'%(len(raw)//4),raw));k=5;changed=[];frag_coord=[]
    while k<len(w):
        cnt=w[k]>>16;op=w[k]&65535
        if op==16 and cnt==3 and w[k+2]==8:w[k+2]=7;changed.append(k+2)
        if op==71 and cnt>=4 and w[k+2]==11 and w[k+3]==15:frag_coord.append(w[k+1])
        k+=cnt
    assert len(changed)==1 and not frag_coord,(entry,changed,frag_coord)
    v=struct.pack('<%dI'%len(w),*w)
    assert sum(a!=b for a,b in zip(raw,v))==1
    return v,changed

rows=[]
for entry in ('imp_line_vertex_main','imp_line_fragment_main'):
    r=src[entry];n=pathlib.Path(r['outputs']['spirv']['path']).name.removesuffix('.spirv')
    raw=(t/'old'/r['outputs']['spirv']['path']).read_bytes();assert sha(raw)==r['outputs']['spirv']['sha256']
    refl=(t/'old'/r['outputs']['reflection-json']['path']).read_bytes();msl=(t/'old'/r['outputs']['sl']['path']).read_bytes()
    assert sha(refl)==r['outputs']['reflection-json']['sha256'] and sha(msl)==r['outputs']['sl']['sha256']
    p=t/(n+'.old.raw.spv');p.write_bytes(raw);subprocess.run(['spirv-val',p],check=True)
    if n.endswith('.vert'):
        asm=subprocess.check_output(['spirv-dis','--raw-id','--no-header',p],text=True)
        v,proof=adapt(raw,asm,entry);assert proof['other_builtin_members_unused']
        h,ops=decode(raw);one=next(a[1] for op,a in ops if op==43 and len(a)==3 and a[2]==1 and any(k==21 and x[0]==a[0] and x[1]==32 for k,x in ops))
        for op,a in ops:
            if op==65 and len(a)>=4 and a[2]==proof['root']:a[3]=one;break
        try:adapt(encode(h,ops),asm,entry)
        except AssertionError:proof['negative_non_position_member_rejected']=True
        else:raise AssertionError('invalid Position variant accepted')
        assert proof['negative_non_position_member_rejected']
    else:
        v,changed=normalize_old_fragment(raw,entry);proof={'origin_mode_word_offsets':changed,'no_FragCoord_builtin':True}
    vf=t/(n+'.old.typed.spv');vf.write_bytes(v);subprocess.run(['spirv-val',vf],check=True)
    j=json.loads(refl);args=[]
    for x in j['buffers']:args+=['--buffer',f"{x['descriptor_set']}:{x['binding']}:{x['ext_res_0']}"]
    for x in j['sampled_images']:args+=['--texture',f"{x['descriptor_set']}:{x['binding']}:{x['ext_res_0']}"]
    dest=o/(n+'.metallib')
    cmd=[str(t/'typed-work/spirv2air_cli'),str(vf),str(dest),'--platform','ios','--min-os','11','--entry-point',entry,'--direct-bindings','--legacy-ios11-msl12','--native-varying-names',*args]
    q=subprocess.run(cmd,capture_output=True,text=True,timeout=30);(o/(n+'.generate.log')).write_text(q.stdout+q.stderr);assert q.returncode==0,q.stdout+q.stderr
    b=dest.read_bytes();subprocess.run(cmd,check=True);assert dest.read_bytes()==b
    air,tags=inspect_mtlb(b,entry);typed=verify_air(air,entry,n)
    (o/(n+'.air')).write_bytes(air)
    groups=json.loads((t/'old/original-groups.json').read_text());order=groups[r['group']]['members'].index(r['outputs']['sl']['path'].removeprefix('generated/'))
    rows.append(dict(entry=entry,shader=n,group=r['group'],order=order,stage=stock[entry]['type'],source_sha256=r['sha256'],original_spirv_sha256=sha(raw),used_spirv_sha256=sha(v),variant_proof=proof,msl_sha256=sha(msl),reflection_sha256=sha(refl),stock_air_sha256=stock[entry]['air_sha256'],air_sha256=sha(air),air_filename=n+'.air',metallib_sha256=sha(b),metallib_filename=n+'.metallib',raw_typed_layouts=typed,public_tags=tags,exact_old_stock_stage_metadata=True,exact_old_stock_profile=True,Apple_GPU_verified=False))
    print('OLD_LINE_PASS',entry,sha(air),flush=True)
# Exact old stock VATT/VATY names/location/type; no function constants.
assert stock['imp_line_vertex_main']['public_tags']=={'VATT':'0500706f736974696f6e0000806530000180653100028065320003806533000480','VATY':'05000405050505'}
assert stock['imp_line_fragment_main']['public_tags']=={}
tab=o/'line-pair.tsv';tab.write_text('imp_line_vertex_main\t0\t'+str(o/'line.vert.air')+'\tposition:0:4,e0:1:5,e1:2:5,e2:3:5,e3:4:5\t\nimp_line_fragment_main\t1\t'+str(o/'line.frag.air')+'\t\t\n')
subprocess.run([t/'typed-work/pair-writer',tab,o/'line-pair.metallib'],check=True)
vr=json.loads((t/'old'/src['imp_line_vertex_main']['outputs']['reflection-json']['path']).read_text())
stride=next(x['byte_length'] for x in vr['struct_definitions'] if x['name']=='PerVertexData')
assert stride==56
attrs={str(x['location']):{'format':'Float'+str(x['type']['vec_size']),'offset':x['offset'],'buffer_index':30} for x in vr['stage_inputs']}
assert sorted((int(k),v['offset'],v['format']) for k,v in attrs.items())==[(0,0,'Float2'),(1,8,'Float3'),(2,20,'Float3'),(3,32,'Float3'),(4,44,'Float3')]
(o/'line-vertex.json').write_text(json.dumps({'layouts':{'30':{'stride':stride,'step_function':'PerVertex','step_rate':1}},'attributes':attrs})+'\n')
(o/'old-line-candidate-manifest.json').write_text(json.dumps(dict(rows=rows,Apple_GPU_verified=False,whole_group=False),indent=2)+'\n')
