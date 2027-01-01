#!/usr/bin/env python3
"""Build the already-inventoried Entity typed UBO candidates only; no group replacement."""
import os,pathlib,hashlib,subprocess,struct,re,json,sys,shutil
from raw_air_types import pointer_layout,source_shape

t=pathlib.Path(os.environ['RUNNER_TEMP'])
o=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'lab-output/typed-entity'
base=pathlib.Path(__file__).resolve().parent
w=t/'typed-work'
resume_path=t/'entityresume'
resume_rows={r['entry']:r for r in json.loads((resume_path/'candidate-manifest.json').read_text())['rows']} if resume_path.exists() else {}
assert all(r['independent_typed_abi_pass'] for r in resume_rows.values())
nine54={'advanced_blend.frag','vertices_uber_1.frag','vertices_uber_2.frag'}
nine51={'texture_downsample.frag','gaussian.frag','texture_downsample_bounded.frag','texture_downsample_gles.frag','yuv_to_rgb_filter.frag','color_matrix_color_filter.frag'}
meta={r['shader']:r for r in json.loads((t/'raw/summary.json').read_text())['results']}
prior={r['shader']:r for r in json.loads((t/'entity/summary.json').read_text())['results']}
ref=json.loads((t/'entity/legacy-reference-details.json').read_text())
inventory={r['shader']:r for r in json.loads((base/'production-typed-ubo-inventory.json').read_text())['rows'] if r['group']=='Entity'}
layouts={(r['shader'],r['buffer']):r for r in json.loads((base/'production-typed-ubo-layouts.json').read_text())['checks'] if r['group']=='Entity'}
variants={r['shader']:r for r in json.loads((base/'entity-production-input-variants.json').read_text())}
idfolder={18325286382:'originalsolid',18326156134:'blur',18325378325:'vertex',18325778928:'half',18331126069:'entity'}
reuse_names={r['shader'] for r in json.loads((t/'representatives/representatives.json').read_text())}
assert len(inventory)==57 and len(variants)==57 and len(layouts)==69 and all(q['admitted'] for q in layouts.values())
old_writer=[x.split('\t') for x in (t/'entity/writer-input.tsv').read_text().splitlines()]
assert len(old_writer)==57 and len({x[0] for x in old_writer})==57
byentry={r['entry']:r for r in inventory.values()}
sha=lambda b:hashlib.sha256(b).hexdigest()

def ir(air,name):
    off,n=struct.unpack_from('<2I',air,8);bc=t/(name+'.bc');bc.write_bytes(air[off:off+n])
    return subprocess.check_output([os.environ['AIR_DIS'],str(bc),'-o','-'],text=True)
def body(ir,entry):
    m=re.search(r'^define [^\n]*@'+entry+r'\([^\n]*\{[\s\S]*?^\}',ir,re.M|re.S);assert m
    return m.group(0)
def canonical_body(ir,entry):
    aliases={};lines=[]
    def fix(s):
        for k in range(30):
            z=re.sub(r'%\d+',lambda m:aliases.get(m.group(0),m.group(0)),s)
            if z==s:return s
            s=z
        raise AssertionError('alias cycle')
    for line in body(ir,entry).splitlines():
        line=re.sub(r'^(\d+):\s*(?:;.*)?$',r'%\1:',line);line=fix(line)
        m=re.fullmatch(r'\s*(%\d+) = bitcast (ptr(?: addrspace\(\d+\))?) (%\d+) to (ptr(?: addrspace\(\d+\))?)',line)
        if m and m.group(2)==m.group(4):aliases[m.group(1)]=m.group(3);continue
        if line.startswith('define'):line=re.sub(r'\s+(local_unnamed_addr|#\d+)(?=\s|$)','',line)
        lines.append(line)
    ids={}
    return re.sub(r'%\d+',lambda m:'%v'+str(ids.setdefault(m.group(0),len(ids))),'\n'.join(lines))
def metadata(ir):
    nodes={int(m.group(1)):m.group(2) for m in re.finditer(r'^!(\d+) = (!\{.*\})$',ir,re.M)}
    def expand(v,depth=0):
        assert depth<15
        return re.sub(r'(?<=[, {])!(\d+)(?=[,}])',lambda m:expand(nodes[int(m.group(1))],depth+1),v)
    return {m.group(1):expand(m.group(2)) for m in re.finditer(r'^!(air\.[\w.]+) = (!\{.*\})$',ir,re.M)}
def buffers(ir):
    nodes={int(m.group(1)):m.group(2) for m in re.finditer(r'^!(\d+) = (!\{.*\})$',ir,re.M)}
    def expand(v,depth=0):
        assert depth<15
        return re.sub(r'(?<=[, {])!(\d+)(?=[,}])',lambda m:expand(nodes[int(m.group(1))],depth+1),v)
    return sorted(expand(v) for v in nodes.values() if re.match(r'!\{i32 \d+, !"air.buffer"',v))
def globals_and_declarations(ir):
    return sorted(re.sub(r'\s+#\d+(?=\s|$)','',l) for l in ir.splitlines() if l.startswith(('@','declare ')))
def get_source(n):
    q=variants[n];raw=(t/'raw'/(n+'.spv')).read_bytes()
    assert sha(raw)==q['orig']==meta[n]['spirv_sha256']==prior[n]['original_spirv_sha256']
    if q['method']=='artifact':v=(t/idfolder[q['artifact']]/q['path']).read_bytes()
    elif q['method']=='raw':v=raw
    else:
        assert q['method']=='normalized'
        z=list(struct.unpack('<%dI'%(len(raw)//4),raw));i=5;ch=[]
        while i<len(z):
            count=z[i]>>16;op=z[i]&65535
            if op==16 and count==3 and z[i+2]==8:z[i+2]=7;ch.append(i+2)
            i+=count
        assert len(ch)==1
        v=struct.pack('<%dI'%len(z),*z)
    assert sha(v)==q['used']==prior[n]['used_spirv_sha256']
    f=t/(n+'.batch.spv');f.write_bytes(v);subprocess.run(['spirv-val',f],check=True)
    return f,sha(v)
def build_one(order,cols):
    entry=cols[0];n=byentry[entry]['shader'];r=meta[n];p=prior[n];inv=inventory[n]
    if entry in resume_rows:
        accepted=resume_rows[entry];assert accepted['order']==order and accepted['shader']==n and accepted['independent_typed_abi_pass']
        for ext,key in [('air','air_sha256'),('metallib','metallib_sha256')]:
            filename=n+'.'+ext;b=(resume_path/filename).read_bytes();assert sha(b)==accepted[key];(o/filename).write_bytes(b)
        shutil.copyfile(resume_path/(n+'.ll'),o/(n+'.ll'))
        return accepted|{'resumed_from_artifact18381556319':True}
    src,used=get_source(n);dest=o/(n+'.metallib')
    if not inv['buffers']:
        b=(t/'entity'/(n+'.legacy.metallib')).read_bytes();method='original-no-buffer-unchanged';dest.write_bytes(b)
    elif n in reuse_names:
        b=(t/'representatives'/(n+'.metallib')).read_bytes();method='verified-representative';dest.write_bytes(b)
    elif n in ('solid_fill.vert','solid_fill.frag'):
        stage=n.split('.')[-1];b=(t/'solid'/(stage+'.metallib')).read_bytes();method='verified-solid-fill';dest.write_bytes(b)
    else:
        gen=(t/'typed-work54' if n in nine54 else t/'typed-work51') if resume_rows else w
        assert not resume_rows or n in nine54|nine51
        cmd=[str(gen/'spirv2air_cli'),str(src),str(dest),'--platform','ios','--min-os','11','--entry-point',entry,'--direct-bindings','--legacy-ios11-msl12','--native-varying-names',*r['bindings']]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
        (o/(n+'.generate.log')).write_text(q.stdout+q.stderr)
        assert q.returncode==0,q.stdout+q.stderr
        b=dest.read_bytes()
        subprocess.run(cmd,check=True,timeout=30);assert dest.read_bytes()==b
        method='source-regenerated'
    bo,bs=struct.unpack_from('<2Q',b,72);air=b[bo:bo+bs];assert air[:4]==bytes.fromhex('dec0170b')
    oldair=(t/'entity'/(n+'.legacy.air')).read_bytes();assert sha(oldair)==p['air_sha256']==inv['sha']
    actual=ir(air,n+'-new');old=ir(oldair,n+'-old')
    (o/(n+'.air')).write_bytes(air);(o/(n+'.ll')).write_text(actual)
    assert buffers(actual)==buffers(old)==sorted(x for x in ref[entry]['stage_binding_metadata'] if re.match(r'!\{i32 \d+, !"air.buffer"',x))
    assert metadata(actual)==metadata(old),('AIR metadata differs',n)
    assert globals_and_declarations(actual)==globals_and_declarations(old),('declarations or specialization globals differ',n)
    assert canonical_body(actual,entry)==canonical_body(old,entry),('executable differs beyond no-op pointer cast',n)
    verified=[]
    for q in inv['buffers']:
        layout=layouts[(n,q['typename'])];expected=source_shape(layout['sourceLayout']['layout'])
        actualtype=pointer_layout(air,entry,q['arg'])
        assert actualtype['address_space']==2 and actualtype['pointee']==expected,(n,q['typename'],actualtype,expected)
        assert expected['size']==q['size'] and expected['align']==q['align'],(n,q['typename'])
        verified.append(dict(arg=q['arg'],slot=q['slot'],name=q['typename'],size=q['size'],align=q['align'],raw_type=actualtype['raw_type'],actual_layout=actualtype['pointee']))
    if not inv['buffers']:assert air==oldair
    assert sha((t/'raw'/(n+'.json')).read_bytes())==inv['reflection_sha']
    assert sha((t/'raw'/(n+'.metal')).read_bytes())==inv['original_msl_sha']
    return dict(order=order,shader=n,entry=entry,stage=int(cols[1]),source_method=method,original_spirv_sha256=inv['original_spirv_sha'],used_spirv_sha256=used,reflection_sha256=inv['reflection_sha'],msl_sha256=inv['original_msl_sha'],old_air_sha256=sha(oldair),air_filename=n+'.air',air_sha256=sha(air),air_bytes=len(air),metallib_filename=n+'.metallib',metallib_sha256=sha(b),metallib_bytes=len(b),writer_attributes=cols[3],writer_constants=cols[4],raw_typed_layouts=verified,exact_original_metadata=True,exact_specialization_globals=True,exact_executable_after_only_noop_cast_and_numbering=True,physical_gpu_verified=False)

o.mkdir(parents=True,exist_ok=True)
rows=[];blocked=[]
for i,cols in enumerate(old_writer):
    n=byentry[cols[0]]['shader']
    try:
        q=build_one(i,cols);rows.append(q);print('ENTRY_PASS',n,q['source_method'],q['air_sha256'],flush=True)
    except Exception as e:
        blocked.append(dict(shader=n,entry=cols[0],order=i,error=repr(e)));print('ENTRY_BLOCKED',n,repr(e),flush=True)
        for ext in ('air','metallib','ll'):
            (o/(n+'.'+ext)).unlink(missing_ok=True)
(o/'candidate-manifest.json').write_text(json.dumps(dict(scope='Individual Entity original order; not a replacement full MTLB or framework',rows=rows,blocked=blocked),indent=2)+'\n')
print('ENTITY_TYPED_BATCH',len(rows),len(blocked),'buffer_args',sum(len(q['raw_typed_layouts']) for q in rows),flush=True)
if not rows:sys.exit(1)
