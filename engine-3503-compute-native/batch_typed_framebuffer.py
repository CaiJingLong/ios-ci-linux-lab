#!/usr/bin/env python3
"""Generate only 2 exact framebuffer typed UBO candidates. Original Metal GPU input fetch is not verified."""
import os,pathlib,sys,json,re,hashlib,struct,subprocess
from raw_air_types import pointer_layout,source_shape

t=pathlib.Path(os.environ['RUNNER_TEMP']);o=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'lab-output/typed-framebuffer'
base=pathlib.Path(__file__).resolve().parent
inventory={r['shader']:r for r in json.loads((base/'production-typed-ubo-inventory.json').read_text())['rows'] if r['group']=='Framebuffer'}
layouts={(r['shader'],r['buffer']):r for r in json.loads((base/'production-typed-ubo-layouts.json').read_text())['checks'] if r['group']=='Framebuffer'}
meta={r['shader']:r for r in json.loads((t/'raw/summary.json').read_text())['results']}
prior={r['shader']:r for r in json.loads((t/'framebuffer/summary.json').read_text())['results']}
ref=json.loads((t/'framebuffer/modern-framebuffer-reference-details.json').read_text())
writer=[x.split('\t') for x in (t/'framebuffer/writer-input.tsv').read_text().splitlines()]
sha=lambda b:hashlib.sha256(b).hexdigest()
assert len(inventory)==2 and len(layouts)==2 and len(writer)==2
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
    for l in body(ir,entry).splitlines():
        l=re.sub(r'^(\d+):\s*(?:;.*)?$',r'%\1:',l);l=fix(l)
        q=re.fullmatch(r'\s*(%\d+) = bitcast (ptr(?: addrspace\(\d+\))?) (%\d+) to (ptr(?: addrspace\(\d+\))?)',l)
        if q and q.group(2)==q.group(4):aliases[q.group(1)]=q.group(3);continue
        if l.startswith('define'):l=re.sub(r'\s+(local_unnamed_addr|#\d+)(?=\s|$)','',l)
        lines.append(l)
    ids={}
    return re.sub(r'%\d+',lambda m:'%v'+str(ids.setdefault(m.group(0),len(ids))),'\n'.join(lines))
def metadata(ir):
    nodes={int(m.group(1)):m.group(2) for m in re.finditer(r'^!(\d+) = (!\{.*\})$',ir,re.M)}
    def expand(v,depth=0):
        assert depth<15
        return re.sub(r'(?<=[, {])!(\d+)(?=[,}])',lambda m:expand(nodes[int(m.group(1))],depth+1),v)
    return {m.group(1):expand(m.group(2)) for m in re.finditer(r'^!(air\.[\w.]+) = (!\{.*\})$',ir,re.M)}
def globals_and_declarations(ir):
    return sorted(re.sub(r'\s+#\d+(?=\s|$)','',l) for l in ir.splitlines() if l.startswith(('@','declare ')))

rows=[];blocked=[]
for i,cols in enumerate(writer):
    entry=cols[0];n=next(x for x,r in inventory.items() if r['entry']==entry);r=meta[n];p=prior[n];inv=inventory[n]
    try:
        raw=(t/'raw'/(n+'.spv')).read_bytes();assert sha(raw)==p['original_spirv_sha256']==inv['original_spirv_sha']
        v=(t/'position'/(n+'.position.spv')).read_bytes() if n.endswith('.vert') else raw
        assert sha(v)==p['used_spirv_sha256'];src=t/(n+'.typed.spv');src.write_bytes(v);subprocess.run(['spirv-val',src],check=True)
        dest=o/(n+'.metallib')
        cmd=[str(t/'typed-work/spirv2air_cli'),str(src),str(dest),'--platform','ios','--min-os','11','--entry-point',entry,'--direct-bindings','--legacy-ios11-msl12','--native-varying-names',*r['bindings']]
        subprocess.run(cmd,check=True);b=dest.read_bytes();subprocess.run(cmd,check=True);assert dest.read_bytes()==b
        bo,bs=struct.unpack_from('<2Q',b,72);air=b[bo:bo+bs]
        oldair=(t/'framebuffer'/(n+'.legacy.air')).read_bytes();assert sha(oldair)==p['air_sha256']==inv['sha']
        a=ir(air,n+'-new');old=ir(oldair,n+'-old')
        assert metadata(a)==metadata(old) and globals_and_declarations(a)==globals_and_declarations(old)
        assert canonical_body(a,entry)==canonical_body(old,entry)
        verified=[]
        for q in inv['buffers']:
            layout=layouts[(n,q['typename'])];assert layout['admitted']
            expected=source_shape(layout['sourceLayout']['layout']);real=pointer_layout(air,entry,q['arg'])
            assert real['address_space']==2 and real['pointee']==expected
            assert expected['size']==q['size'] and expected['align']==q['align']
            verified.append(dict(arg=q['arg'],slot=q['slot'],name=q['typename'],size=q['size'],align=q['align'],raw_type=real['raw_type'],actual_layout=real['pointee']))
        (o/(n+'.air')).write_bytes(air);(o/(n+'.ll')).write_text(a)
        assert sha((t/'raw'/(n+'.json')).read_bytes())==inv['reflection_sha']
        assert sha((t/'raw'/(n+'.metal')).read_bytes())==inv['original_msl_sha']
        # Rerun exact prior controlled host fixture, only actual shader body changes.
        host=(t/'framebuffer'/(n+'.host.ll')).read_text()
        patt=r'^define [^\n]*@'+entry+r'\([^\n]*\{[\s\S]*?^\}'
        new=body(a,entry);new=re.sub(r'\s+local_unnamed_addr(?=\s)','',new);new=re.sub(r'\s+#\d+(?=\s|$)','',new)
        host,num=re.subn(patt,lambda _:new,host,flags=re.M);assert num==1
        ll=t/(n+'.typed-host.ll');ll.write_text(host);exe=t/(n+'.typed-host')
        q=subprocess.run(['clang','-O0',ll,t/'framebuffer'/(n+'.host.c'),'-lm','-o',exe],capture_output=True,text=True)
        (o/(n+'.host-build.log')).write_text(q.stdout+q.stderr);assert q.returncode==0,q.stderr
        q=subprocess.run([exe],capture_output=True,text=True,timeout=45);(o/(n+'.host-run.log')).write_text(q.stdout+q.stderr);assert q.returncode==0,q.stderr
        print('FRAMEBUFFER_HOST',n,q.stdout,flush=True)
        rows.append(dict(order=i,shader=n,entry=entry,stage=int(cols[1]),source_method='source-regenerated',original_spirv_sha256=inv['original_spirv_sha'],used_spirv_sha256=sha(v),reflection_sha256=inv['reflection_sha'],msl_sha256=inv['original_msl_sha'],old_air_sha256=sha(oldair),air_filename=n+'.air',air_sha256=sha(air),air_bytes=len(air),metallib_filename=n+'.metallib',metallib_sha256=sha(b),metallib_bytes=len(b),writer_attributes=cols[3],writer_constants=cols[4],raw_typed_layouts=verified,exact_original_metadata=True,exact_specialization_globals=True,exact_executable_after_only_noop_cast_and_numbering=True,controlled_host_result=q.stdout,physical_gpu_verified=False))
    except Exception as e:
        blocked.append(dict(shader=n,entry=entry,order=i,error=repr(e)));print('FRAMEBUFFER_BLOCKED',n,repr(e),flush=True)
        for ext in ('air','metallib','ll'):(o/(n+'.'+ext)).unlink(missing_ok=True)
(o/'candidate-manifest.json').write_text(json.dumps(dict(scope='Two original Framebuffer individual candidates only; no actual Apple GPU/MSAA',rows=rows,blocked=blocked),indent=2)+'\n')
if not rows:sys.exit(1)
