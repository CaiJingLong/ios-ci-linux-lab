"""Exact scoped native PRODUCT pure-Linux candidate, no publish or device claim."""
import pathlib,hashlib,io,json,os,struct,subprocess,sys,tarfile,zipfile,copy,plistlib,uuid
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
# Exact retained Translation probe, separate App snapshot and signer.
z=art(18452412813,7569884,'30334f786adb6844c52fa5423c3bc291822f527749bc5f8dde8e8e5ebd320350',53265928285,'de6d84993e269b5079d1f3e46008ca6efc3d5081')
nb=check(z.read('native-PRODUCT-pure-linux-diagnostic.dylib'),NEW,17586744);link=json.loads(z.read('native-link-receipt.json'));assert link['sha256']==NEW and link['exit']==0 and link['static_product_gate'] and not link['undefined'] and not link['duplicates']
orig=art(18444314766,7479952,'323ad38cc9e3488f5fa0372977b657788eff1db91f635152aac9067994a128e1',53246605426,'71ae0414e8d978bfdb61cd6b77953fb17a95c79c')
prior=json.loads(check(orig.read('proof.json'),'0f8ca4e3c08023b923e1d952ac46ee1dc8aeffcb20274d80500eaeea3afc71ef',1817));assert prior['unsigned'] and prior['engine_revision']==PIN and not prior['physical_translation_verified']
oldipa=check(orig.read('HybridTranslationProbe-unsigned.ipa'),'9c7fea9115d522224a1529c3be20b73e3fd81607aa4c32dc25e09d7871c7e534',7503882)
candidate=W/'native-PRODUCT-pure-linux-diagnostic.dylib';candidate.write_bytes(nb);receipt=W/'native-link-receipt.json';receipt.write_bytes(z.read('native-link-receipt.json'));ipap=W/'HybridTranslationProbe-unsigned.ipa';ipap.write_bytes(oldipa)
pin=W/'pinned-snapshot.h';subprocess.run(['curl','-fLsS','--retry','2','--max-time','120','https://raw.githubusercontent.com/dart-lang/sdk/a1c36d80a694895d4174b7229251261d7d524d2d/runtime/vm/snapshot.h','-o',str(pin)],check=True)
subprocess.run([sys.executable,str(P(__file__).resolve().parent/'translation-feature-proof.py'),str(candidate),str(receipt),str(ipap),str(pin),str(O/'translation-aot-proof')],check=True)
f=json.loads((O/'translation-aot-proof/result.json').read_text());assert f['candidate_sha256']==NEW and f['original_app_sha256']==prior['new_aot']['sha256']=='d76be34a2eef5a70590f29be72184b5d574766550f686b1c77ffc62f092a7b22' and f['exact_bytes_equal'] and f['actual_JIT_different_negative_control']
cur=inspect(nb,6,True);assert len(cur['exports'])==174 and len(cur['actual_imports'])==924 and cur['install_name']==['@rpath/Flutter.framework/Flutter']
prefix='Payload/HybridFlutter.app/';oldapp={};modes={}
with zipfile.ZipFile(io.BytesIO(oldipa)) as p:
 assert p.testzip() is None and len(p.infolist())==16
 for x in p.infolist():
  assert x.filename.startswith(prefix);n=safe(x.filename[len(prefix):]);assert n not in oldapp
  oldapp[n]=p.read(x);modes[n]=(x.external_attr>>16)&0o777
path='Frameworks/Flutter.framework/Flutter';assert sha(oldapp[path])==OLD
app_aot='Frameworks/App.framework/App';assert sha(oldapp[app_aot])==f['original_app_sha256']
runner=inspect(oldapp['Runner'],2,True);assert runner['sha256']==prior['runner']['sha256']=='25c11f00ef93ad964e3d9a74cf514649fa4e1fa727e22ccc931559cba0f3998d'
refs={n for n,v in runner['actual_imports'].items() if v['provider']=='@rpath/Flutter.framework/Flutter'};assert refs and refs<=set(cur['exports'])
bundle=plistlib.loads(oldapp['Info.plist'])['CFBundleIdentifier'];assert bundle=='com.example.ioscilinuxlab.translationprobe' and bundle!='com.example.ioscilinuxlab'
app=dict(oldapp);app[path]=nb;assert [n for n in app if app[n]!=oldapp[n]]==[path]
ipa=O/'PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa'
with zipfile.ZipFile(ipa,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as p:
 for n,b in sorted(app.items()):
  zi=zipfile.ZipInfo(prefix+n);zi.create_system=3;zi.external_attr=(0o100000|modes[n])<<16;zi.compress_type=zipfile.ZIP_DEFLATED;p.writestr(zi,b)
with zipfile.ZipFile(ipa) as p:
 assert p.testzip() is None and set(p.namelist())=={prefix+n for n in app}
 for x in p.infolist():
  n=x.filename[len(prefix):];assert row(p.read(x),(x.external_attr>>16)&0o777)==row(app[n],modes[n])
def uid(b):
 h=struct.unpack_from('<8I',b);off=32;us=[]
 for _ in range(h[4]):
  c,s=struct.unpack_from('<II',b,off)
  if c==0x1b:us.append(str(uuid.UUID(bytes=b[off+8:off+24])).upper())
  off+=s
 assert len(us)==1 and off==32+h[5];return us[0]
for n,h,size in [('main.dart','95a47f1cd588fb63c6b59b1911ecdb9fd941ab70981743823c2c1555ce0e9613',3099),('README.md','6a153b6ef5005ff5100a42bdea0350f0d28b1147babcae8cc441fb080fcb1a1f',1618),('compiler-manifest.json','d83878eb3ad8ef2ed3d6ee69c9f425b88a10d768380370d6259b8cfe1e9e2fca',2550),('sign-device-app.sh','33a4342a15c59766a22a0dae78bb55d3ba8a08d0b5de795beabf0525d275ccfb',2250)]:
 (O/('README-original-probe.md' if n=='README.md' else n)).write_bytes(check(orig.read(n),h,size))
subprocess.run(['bash','-n',str(O/'sign-device-app.sh')],check=True)
normal=art(18449088193,13179523,'6fb0ee10ea1a156b04ab54e55d65d9a8ce093df694c5ff700cbc8b03b072d29a',53258566855,'87c11536d2aea2c2fa019781c5f6c45418f04498')
for n,size,h in [('THIRD-PARTY-NOTICES-prior-v3.zip',149531,'06369d9d224571ec2509010bce99a0e4010679428677590332455de0843684b6'),('PRODUCT-source-notices.zip',88822,'d92497f8dc9a521704236d5f920e1cd1718880cfe1c297cc8283f429524decb0')]:
 b=check(normal.read(n),h,size);assert zipfile.ZipFile(io.BytesIO(b)).testzip() is None;(O/n).write_bytes(b)
(O/'README-CANDIDATE.md').write_text("""# Separate Translation smoke candidate (PRODUCT pure-Linux native)
Only the Flutter runtime binary is replaced, preserving the exact original Translation-specific source-built App AOT, Runner, UI assets, metadata, and separate bundle ID. Its own original App snapshot version and full default feature string passed the actual bounded ARM64 emulation; not the ordinary sample App's proof.
This remains unsigned and experimental, and the native Engine uses five Linux source-derived Translation wrapper objects replacing the earlier Mac object. Genuine Apple SDK verified the isolated wrapper references; complete candidate SDK validation is separately measured. No physical device or actual system Translation/GPU/runtime acceptance is claimed.

Use your own local Xcode development provisioning and a separate registered bundle ID (default `com.example.ioscilinuxlab.translationprobe`, or another unique registered ID distinct from ordinary probe). Sign using supplied exact original signing helper and the extracted `Payload/HybridFlutter.app`. Launch the very same registered bundle ID.

Acceptance sequence on iPhone: first frame and asset; empty-string negative control must not present a sheet; request count increments, call returns independently of sheet; English request presents native system sheet, dismiss; tap counter increments; Spanish request opens again, dismiss; background/foreground, repeat. Record screen observation and any failure/crash. A returned platform-channel callback is NOT proof a sheet opens; a visible sheet does not by itself verify actual language conversion, installed languages, internet/offline behavior, or iPad selected-range popover. Do not include signing credentials or private content in reports.
""")
write('translation-candidate-provenance.json',{'scope':'separate unsigned Translation-specific PRODUCT pure-Linux candidate; no public release or device proof','engine_revision':PIN,'actual_final_native_artifact':18452412813,'original_translation_probe_artifact':18444314766,'original_translation_ipa_sha256':sha(oldipa),'candidate_ipa_sha256':sha(ipa.read_bytes()),'candidate_ipa_bytes':ipa.stat().st_size,'bundle_identifier':bundle,'ordinary_bundle_identifier':'com.example.ioscilinuxlab','only_changed_runtime_file':path,'all_15_other_members_identical_bytes_and_modes':True,'actual_runner_framework_imports_all_present':sorted(refs),'exact_unchanged_signing_helper_sha256':'33a4342a15c59766a22a0dae78bb55d3ba8a08d0b5de795beabf0525d275ccfb','actual_binary_uuids':{n:{'sha256':sha(app[n]),'uuid':uid(app[n])} for n in ('Runner',path,app_aot)},'actual_app_AOT_independent_full_feature_proof_passed':True,'mac_only_translation':False,'pure_linux_source_derived_translation_wrapper':True,'actual_apple_sdk_full_gate_not_claimed':True,'old_ipa_members':{n:row(b,modes[n]) for n,b in oldapp.items()},'new_ipa_members':{n:row(b,modes[n]) for n,b in app.items()},'physical_sheet_opening_verified':False,'physical_language_conversion_verified':False,'physical_iPad_popover_verified':False})
(O/'SHA256SUMS').write_text(sha(ipa.read_bytes())+'  '+ipa.name+'\n')
print('TRANSLATION_PRODUCT_NATIVE_SEPARATE_UNSIGNED_CANDIDATE',sha(ipa.read_bytes()),ipa.stat().st_size,flush=True)
