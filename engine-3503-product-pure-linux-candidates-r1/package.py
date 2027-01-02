"""Exact scoped native PRODUCT pure-Linux candidate, no publish or device claim."""
import pathlib,hashlib,io,json,os,struct,subprocess,sys,tarfile,zipfile,copy,uuid
P=pathlib.Path;W,O=map(P,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P(__file__).resolve().parent.parent/'engine-3503-product-hybrid-strict-r1'))
from prior_assemble import exports_trie
sha=lambda b:hashlib.sha256(b).hexdigest()
REPO='CaiJingLong/ios-ci-linux-lab';PIN='95122026668d749d712dbdb069255e7385e5029f';NEW='ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9';OLD='607ae7e4f16e2b14c48b788c1127b8cd6617fe2784d612383170d0a65ca3168e'
def write(n,x):(O/n).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def check(b,h,size=None):assert sha(b)==h and (size is None or len(b)==size);return b
def get(tag,name,size,digest):
 p=W/name;subprocess.run(['curl','-fLsS','--retry','2','--max-time','240','https://github.com/'+REPO+'/releases/download/'+tag+'/'+name,'-o',str(p)],check=True);return check(p.read_bytes(),digest,size)
def art(aid,size,digest,run,head):
 m=json.loads(subprocess.check_output(['gh','api',f'repos/{REPO}/actions/artifacts/{aid}']));assert m['id']==aid and m['size_in_bytes']==size and m['digest']=='sha256:'+digest and m['workflow_run']['id']==run and m['workflow_run']['head_sha']==head and not m['expired']
 p=W/(str(aid)+'.zip')
 with p.open('wb') as f:subprocess.run(['gh','api',f'repos/{REPO}/actions/artifacts/{aid}/zip'],stdout=f,check=True)
 z=zipfile.ZipFile(io.BytesIO(check(p.read_bytes(),digest,size)));assert z.testzip() is None;return z
def row(b,mode):return {'bytes':len(b),'sha256':sha(b),'mode':oct(mode)}
def safe(n):p=P(n);assert not p.is_absolute() and '..' not in p.parts;return n
def inspect(b,kind,check_chain=False,import_filter=None):
    magic,cpu,sub,ft,n,sz,flags,res=struct.unpack_from("<8I",b)
    assert magic==0xfeedfacf and cpu==0x100000c and ft==kind and 32+sz<=len(b)
    off=32;ver=[];loads=[];ids=[];rpaths=[];sym=None;exp=None;chain=None;entry=[];sections=[]
    for _ in range(n):
        c,size=struct.unpack_from("<II",b,off);assert size>=8 and off+size<=32+sz
        seg=b[off:off+size]
        if c==0x32:ver.append(struct.unpack_from("<III",seg,8))
        if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20,0x8000001c):
            o=struct.unpack_from("<I",seg,8)[0];assert 0<o<size
            name=seg[o:seg.index(b"\0",o)].decode()
            if c==0xd:ids.append(name)
            elif c==0x8000001c:rpaths.append(name)
            else:
                cur,compat=struct.unpack_from("<II",seg,16)
                loads.append(dict(path=name,command=hex(c),current=cur,compat=compat))
        if c==2:sym=struct.unpack_from("<IIII",seg,8)
        if c==0x80000033:exp=struct.unpack_from("<II",seg,8)
        if c in (0x22,0x80000022):
            fallback=struct.unpack_from("<II",seg,40)
            if fallback[1] and not exp:exp=fallback
        if c==0x80000034:chain=struct.unpack_from("<II",seg,8)
        if c==0x80000028:entry.append(struct.unpack_from("<QQ",seg,8))
        if c==0x19:
            for i in range(struct.unpack_from("<I",seg,64)[0]):
                s=seg[72+i*80:72+(i+1)*80];sections.append((s[16:32].split(b"\0",1)[0].decode(),s[:16].split(b"\0",1)[0].decode(),struct.unpack_from("<Q",s,40)[0]))
        off+=size
    assert off==32+sz and len(ver)==1 and ver[0][0]==2
    if kind in (2,6):assert flags&0x80 and not flags&0x100
    raw={};defs={};imports={}
    def add(name,ord,weak,source):
        if import_filter is not None and name not in import_filter:return
        assert 1<=ord<=len(loads),(name,ord)
        d={"provider":loads[ord-1]["path"],"weak":bool(weak)}
        if name not in imports:imports[name]={**d,"sources":[]}
        assert all(imports[name][k]==v for k,v in d.items()),(name,imports[name],d)
        imports[name]["sources"].append(source)
    if sym:
        so,ns,st,ss=sym;assert so+16*ns<=len(b) and st+ss<=len(b)
        for j in range(ns):
            ni,t,s,d,v=struct.unpack_from("<IBBHQ",b,so+16*j)
            if t&0xe0 or not t&1 or not ni:continue
            name=b[st+ni:b.index(b"\0",st+ni,st+ss)].decode()
            if not t&0x0e and not v:
                raw[name]=dict(weak=bool(d&0x40),desc=d)
                if kind!=1:add(name,d>>8,d&0x40,"nlist")
            else:defs[name]=dict(type=t,section=s,value=v)
    if chain and check_chain:
        o,size=chain;assert o+size<=len(b) and size>=28
        version,starts,ioff,symoff,nimp,fmt,sfmt=struct.unpack_from("<IIIIIII",b,o)
        assert version==0 and sfmt==0 and fmt in (1,2,3)
        for i in range(nimp):
            if fmt in (1,2):
                packed=struct.unpack_from("<I",b,o+ioff+i*(4 if fmt==1 else 8))[0];ord=packed&255;weak=(packed>>8)&1;nameoff=packed>>9
                if ord&128:ord-=256
            else:
                packed=struct.unpack_from("<Q",b,o+ioff+i*16)[0];ord=packed&65535;weak=(packed>>16)&1;nameoff=packed>>32
                if ord&32768:ord-=65536
            begin=o+symoff+nameoff;end=b.index(b"\0",begin,o+size)
            add(b[begin:end].decode(),ord,weak,"chained-fixups")
    exports=sorted(exports_trie(b[exp[0]:sum(exp)])) if exp and exp[1] else []
    return dict(sha256=sha(b),bytes=len(b),platform=ver[0],flags=hex(flags),filetype=kind,install_name=ids,rpaths=rpaths,loads=loads,undefined=raw,defined=defs,actual_imports=imports,exports=exports,entry=entry,sections=sections)
z=art(18452412813,7569884,'30334f786adb6844c52fa5423c3bc291822f527749bc5f8dde8e8e5ebd320350',53265928285,'de6d84993e269b5079d1f3e46008ca6efc3d5081')
nb=check(z.read('native-PRODUCT-pure-linux-diagnostic.dylib'),NEW,17586744);link=json.loads(z.read('native-link-receipt.json'));feature=json.loads(z.read('native-feature-proof/result.json'));call=json.loads(z.read('native-snapshot-call-proof.json'));cabi=json.loads(z.read('exact-cabi-replacements.json'));assert link['sha256']==feature['candidate_sha256']==call['candidate_sha256']==NEW and link['exit']==0 and not link['undefined'] and not link['duplicates'] and link['static_product_gate'] and feature['exact_bytes_equal'] and feature['actual_JIT_different_negative_control'] and call['actual_version_and_feature_compare_imports_verified'] and cabi['all_604_final_raw_bad_symbol_scan_empty']
cur=inspect(nb,6,True);assert cur['install_name']==['@rpath/Flutter.framework/Flutter'] and len(cur['exports'])==174 and len(cur['actual_imports'])==924
actual=json.loads(z.read('native-actual-macho.json'));assert set(cur['exports'])==set(actual['exports']) and {k:v['provider'] for k,v in cur['actual_imports'].items()}==actual['imports']
framework_tag='lab-engine-v3.50.3-hybrid-framework-r1';ipa_tag='lab-engine-v3.50.3-hybrid-device-app-r1'
oldfw=get(framework_tag,'hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz',6400615,'5ad3311f9555bca78375bdbbf6dddc2b87ae254dc599aca409c67cc99a6056fe')
proof=json.loads(get(framework_tag,'diagnostic-static-gate.json',557874,'fe00149654835625bf400c224b285828e768bcb5ba5125bb78357b0438cc647e'))
oldm={};oldfiles={};oldmodes={}
with tarfile.open(fileobj=io.BytesIO(oldfw)) as t:
 oldm=json.load(t.extractfile('diagnostic-package-manifest.json'));assert oldm['engine_revision']==PIN and len(oldm['files'])==28
 for f in t.getmembers():
  safe(f.name);assert f.isfile() or f.isdir()
  if not f.isfile() or f.name=='diagnostic-package-manifest.json':continue
  b=t.extractfile(f).read();assert row(b,f.mode)==oldm['files'][f.name]
  oldfiles[f.name]=b;oldmodes[f.name]=f.mode
assert set(oldfiles)==set(oldm['files']) and sha(oldfiles['Flutter.framework/Flutter'])==OLD
consumer={n for n,v in proof['consumer_linked_binary']['actual_imports'].items() if v['provider']=='@rpath/Flutter.framework/Flutter'};assert len(consumer)==30
required=consumer|{n.replace('_OBJC_CLASS_$_','_OBJC_METACLASS_$_') for n in consumer if n.startswith('_OBJC_CLASS_$_')};assert len(required)==57 and required<=set(cur['exports'])
resources=[n for n in oldfiles if n.startswith('Flutter.framework/') and n!='Flutter.framework/Flutter'];assert len(resources)==23 and set(resources)=={'Flutter.framework/'+n for n in proof['source_resource_sha256']}|{'Flutter.framework/Info.plist'}
assert all(sha(oldfiles['Flutter.framework/'+n])==h for n,h in proof['source_resource_sha256'].items())
newfiles=dict(oldfiles);newfiles['Flutter.framework/Flutter']=nb
newfiles['README-DIAGNOSTIC.txt']=b'Flutter 3.50.3 PRODUCT native-linked PURE LINUX diagnostic candidate. Translation uses the five Linux source-derived compatibility wrapper objects; all selected Engine objects Linux; genuine Apple SDK checked isolated wrapper references on Mac only. Exact current runtime with corrected shader framing and six public C ABI corrections. Native actual full AOT default features and original App snapshot version verified, no physical device/GPU, no signing or actual Apple SDK acceptance at packaging time. Not a production or App Store validated binary.\n'
manifest={'scope':'experimental PRODUCT pure-Linux native Framework candidate, not published or device verified','engine_revision':PIN,'chosen_profile':'native-product','source_link_run':53265928285,'source_link_job':164955260125,'source_link_artifact':18452412813,'runtime_verified':False,'mac_only_translation':False,'pure_linux_source_derived_translation_wrapper':True,'all_22_source_resources_unchanged':True,'generated_Info_plist_unchanged':True,'public_exports_57':sorted(required),'files':{n:row(b,oldmodes[n]) for n,b in newfiles.items()}}
newfiles['diagnostic-package-manifest.json']=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode();oldmodes['diagnostic-package-manifest.json']=0o644
tar=O/'pure-linux-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz'
with tarfile.open(tar,'w:gz') as t:
 for n,b in sorted(newfiles.items()):
  ti=tarfile.TarInfo(n);ti.size=len(b);ti.mode=oldmodes[n];ti.mtime=0;t.addfile(ti,io.BytesIO(b))
with tarfile.open(tar,'r:gz') as t:
 assert set(t.getnames())==set(newfiles)
 for f in t:assert row(t.extractfile(f).read(),f.mode)==row(newfiles[f.name],oldmodes[f.name])
prioripa=get(ipa_tag,'HybridFlutter-unsigned.ipa',7406839,'229e6b7a3eb1cf5cb7b62e2f8e1e247a03016248d71a1ff6b19ed8956255d346');priorproof=json.loads(get(ipa_tag,'unsigned-hybrid-device-app-proof.json',5786,'9f9944e9a0a8acbb251a42bca3d78486490abc375b2f0527821d2043fc0a60ac'))
aprefix='Payload/HybridFlutter.app/';oldapp={};modes={}
with zipfile.ZipFile(io.BytesIO(prioripa)) as p:
 assert p.testzip() is None and len(p.infolist())==16
 for f in p.infolist():
  assert f.filename.startswith(aprefix);n=safe(f.filename[len(aprefix):]);b=p.read(f);mode=(f.external_attr>>16)&0o777
  assert row(b,mode)==priorproof['app_files'][n];oldapp[n]=b;modes[n]=mode
path='Frameworks/Flutter.framework/Flutter';assert sha(oldapp[path])==OLD
runner=inspect(oldapp['Runner'],2,True);assert runner['sha256']=='25c11f00ef93ad964e3d9a74cf514649fa4e1fa727e22ccc931559cba0f3998d'
assert runner['rpaths']==['@executable_path/Frameworks'] and runner['platform'][:2]==(2,0xf0000)
ref={n for n,v in runner['actual_imports'].items() if v['provider']=='@rpath/Flutter.framework/Flutter'};assert ref and ref<=set(cur['exports'])
loads=[x for x in runner['loads'] if x['path']=='@rpath/Flutter.framework/Flutter'];assert len(loads)==1 and loads[0]['current']==loads[0]['compat']==0
assert sha(oldapp['Frameworks/App.framework/App'])==feature['original_app_sha256']=='f69e82684bd9f9fbddae55b86f3cda1f1e7d480a4043ea83b873770cc424f4b2'
app=dict(oldapp);app[path]=nb;assert [n for n in app if app[n]!=oldapp[n]]==[path]
ipa=O/'PureLinuxFlutter-PRODUCT-native-unsigned.ipa'
with zipfile.ZipFile(ipa,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as p:
 for n,b in sorted(app.items()):
  zi=zipfile.ZipInfo(aprefix+n);zi.create_system=3;zi.external_attr=(0o100000|modes[n])<<16;zi.compress_type=zipfile.ZIP_DEFLATED;p.writestr(zi,b)
with zipfile.ZipFile(ipa) as p:
 assert p.testzip() is None and set(p.namelist())=={aprefix+n for n in app}
 for f in p.infolist():n=f.filename[len(aprefix):];assert row(p.read(f),(f.external_attr>>16)&0o777)==row(app[n],modes[n])
# Prior exact license/notice archive and source-derived PRODUCT stage notices.
notices=get(framework_tag,'THIRD-PARTY-NOTICES.zip',149531,'06369d9d224571ec2509010bce99a0e4010679428677590332455de0843684b6');assert zipfile.ZipFile(io.BytesIO(notices)).testzip() is None;(O/'THIRD-PARTY-NOTICES-prior-v3.zip').write_bytes(notices)
stage=get('lab-engine-v3.50.3-pure-linux-product-dart-aot-r1','flutter3503-product-dart-aot-stage-r1.tar',110643200,'92f223fc6a0ee32939ab294bbec0ea30604e267e33e7125519ad1f097771f66e')
with tarfile.open(fileobj=io.BytesIO(stage)) as t,zipfile.ZipFile(O/'PRODUCT-source-notices.zip','w',compression=zipfile.ZIP_DEFLATED) as dest:
 sm=json.load(t.extractfile('stage-manifest.json'))
 for f in t:
  if f.name=='SOURCE-PROVENANCE.md' or f.name.startswith('licenses/'):
   body=t.extractfile(f).read();check(body,sm['files'][f.name]['sha256'],sm['files'][f.name]['bytes']);dest.writestr(f.name,body)
for name,size,digest in [('README-SIGN-AND-TEST.md',4791,'4147b52890c47c520ec125a5051508106813bd6a57d677ca62b3353bff1ec747'),('sign-device-app.sh',2317,'dff3bfa584c843bf108b51b705770a705961aa4118e684a04fe3a00d1dd3d71f')]:
 b=get(ipa_tag,name,size,digest);(O/name).write_bytes(b)
(O/'README-CANDIDATE.md').write_text('# Experimental unsigned PRODUCT pure-Linux candidate\n\nOnly the Flutter runtime file differs from the prior unsigned v3 IPA; existing source-built Runner and actual App AOT are byte-identical. The actual final native runtime has all 135 observed official exports, 924 system imports and 174 total exports; exact original App AOT default features pass the bounded native ARM64 diagnostic. Five Linux source-derived Translation objects replace the original Mac Swift TU; all selected Engine objects Linux. Not a stock Engine and no physical-device/GPU/production validation. Use the included existing signing guide with the new IPA filename; it requires your own development certificate/provisioning. Candidate release publishing is not performed here.\n')
for member in ['native-link-receipt.json','native-snapshot-call-proof.json','native-feature-proof/result.json','exact-cabi-replacements.json']:(O/member.replace('/','-')).write_bytes(z.read(member))
def uid(b):
 h=struct.unpack_from('<8I',b);off=32;us=[]
 for _ in range(h[4]):
  c,s=struct.unpack_from('<II',b,off)
  if c==0x1b:us.append(str(uuid.UUID(bytes=b[off+8:off+24])).upper())
  off+=s
 assert len(us)==1 and off==32+h[5];return us[0]
write('candidate-provenance.json',{'scope':'native PRODUCT pure-Linux unsigned candidate layout; no publish or signing/device claim','engine_revision':PIN,'framework_sha256':NEW,'actual_final_link_run':53265928285,'actual_final_link_artifact':18452412813,'exact_previous_source_resources_unchanged':resources,'public_57_exports_verified':sorted(required),'actual_runner_imports_resolved_by_new_public_exports':sorted(ref),'actual_runner_sha256':runner['sha256'],'runner_not_rebuilt_or_relinked_in_this_lane':True,'prior_runner_verified_strict_link':priorproof['actual_strict_executable_link_exit']==0,'actual_binary_uuids':{n:{'sha256':sha(app[n]),'uuid':uid(app[n])} for n in ('Runner',path,'Frameworks/App.framework/App')},'actual_AOT_sha256':feature['original_app_sha256'],'actual_AOT_default_features_exact_match':True,'only_changed_ipa_path':path,'15_other_ipa_files_byte_and_mode_identical':True,'mac_Translation_only':False,'pure_linux_source_derived_translation_wrapper':True,'mac_SDK_validation_separate_job':True,'physical_runtime_verified':False,'archives':{p.name:{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in (tar,ipa)},'ipa_files':{n:row(b,modes[n]) for n,b in app.items()}})
print('ACTUAL_NATIVE_PRODUCT_FRAMEWORK_AND_IPA_CANDIDATES',json.dumps(json.loads((O/'candidate-provenance.json').read_text())['archives']),flush=True)
