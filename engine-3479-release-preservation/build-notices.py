import pathlib,subprocess,json,hashlib,zipfile,os,sys,re,struct,urllib.request,io,tarfile,shutil
repo=os.environ['GITHUB_REPOSITORY'];assert repo=='CaiJingLong/ios-ci-linux-lab'
root=pathlib.Path(os.environ['RUNNER_TEMP'])/'old-engine-release-r1';root.mkdir()
def sh(*v):return subprocess.check_output(v)
def sha(v):return hashlib.sha256(v).hexdigest()
def verify_text(b):
 s=b.decode('utf-8')
 assert not re.search(r'(?i)gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^\\\s"<>]+[?&](?:sig|token|signature)=[^\\\s"<>]+',s)
 return b
def grab(artifact,run,head,size,digest):
 m=json.loads(sh('gh','api',f'repos/{repo}/actions/artifacts/{artifact}'))
 assert m['workflow_run']['id']==run and m['workflow_run']['head_sha']==head and m['size_in_bytes']==size and m['digest']=='sha256:'+digest and not m['expired']
 p=root/f'{artifact}.zip'
 with p.open('wb') as out: subprocess.run(['gh','api',f'repos/{repo}/actions/artifacts/{artifact}/zip'],stdout=out,check=True)
 b=p.read_bytes();assert len(b)==size and sha(b)==digest
 z=zipfile.ZipFile(p);assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
 return z,{'artifact_id':artifact,'run_id':run,'head_sha':head,'source_zip_bytes':size,'source_zip_sha256':digest,'source_action_url':f'https://github.com/{repo}/actions/runs/{run}'}

def hfile(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def json_bytes(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def safe(name):assert name and not name.startswith('/') and '..' not in pathlib.PurePosixPath(name).parts and '\\' not in name
def check(b,size,digest):assert len(b)==size and sha(b)==digest;return b
def outzip(path,files):
 with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name,b in sorted(files.items()):
   safe(name);i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.create_system=3;i.external_attr=0o100644<<16;z.writestr(i,b,compresslevel=9)
 with zipfile.ZipFile(path) as z:assert z.testzip() is None and sorted(z.namelist())==sorted(files)
 return [{'member':n,'bytes':len(b),'sha256':sha(b)} for n,b in sorted(files.items())]
def record(p,source,members=None):
 r={'name':p.name,'bytes':p.stat().st_size,'sha256':hfile(p),'source':source}
 if members is not None:r['members']=members
 return r
def save(d,name,b,source):
 p=d/name;p.write_bytes(b);return record(p,source)
def gh_src(z,source,name):
 b=z.read(name);return b,dict(source,source_member=name,member_bytes=len(b),member_sha256=sha(b))
def nice_group(tag,title,head,body):
 d=root/tag;d.mkdir();return d,{'schema':'lab-engine-release-provenance-v2','tag':tag,'title':title,'target_commitish':head,'experimental':True,'latest':False,'source_artifacts_preserved':True,'no_sdk_or_os_payloads':True,'no_runtime_claim':True,'release_assets':[]},title,head,body
def get_url(u,size,digest):return check(urllib.request.urlopen(u,timeout=90).read(),size,digest)
notices={};notice_index=[]
sky_url='https://storage.googleapis.com/flutter_infra_release/flutter/89c39edfdfae2949f6806e4a315c0c08522238b7/sky_engine.zip'
sky=get_url(sky_url,1545120,'781667bc5e7e89c7fb41256cefd503c33246084dbd2d095063cca1d779c3f0f6')
with zipfile.ZipFile(io.BytesIO(sky)) as z:notice=check(z.read('sky_engine/LICENSE'),1269349,'3c0040023a5789bf56d6bf41fd44f08b21758523d41f128fb7dd6beb398d1191')
notices['licenses/Flutter-3.47.9-official-engine-aggregate-LICENSE']=notice
notice_index.append({'name':'licenses/Flutter-3.47.9-official-engine-aggregate-LICENSE','source':sky_url,'source_zip_sha256':sha(sky),'original_member':'sky_engine/LICENSE','bytes':len(notice),'sha256':sha(notice),'role':'official aggregate original linked dependencies; only license text extracted, no official binary'})
notice_rows=json.loads("[{\"name\":\"reference-objc4-APPLE_LICENSE\",\"url\":\"https://raw.githubusercontent.com/apple-oss-distributions/objc4/objc4-818.2/APPLE_LICENSE\",\"bytes\":19829,\"sha256\":\"e5881019d8766c1e88a5fe1dbca4ba40c78011d41fcb18f6e9f50df60182685b\",\"blob\":\"fe81a60cae982c042a69f97623b427666c455093\",\"role\":\"public ABI declaration/evidence reference only; not a linked provider\"},{\"name\":\"reference-xnu-APPLE_LICENSE\",\"url\":\"https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/APPLE_LICENSE\",\"bytes\":19829,\"sha256\":\"e5881019d8766c1e88a5fe1dbca4ba40c78011d41fcb18f6e9f50df60182685b\",\"blob\":\"fe81a60cae982c042a69f97623b427666c455093\",\"role\":\"public ABI declaration/evidence reference only; not a linked provider\"},{\"name\":\"reference-CF-APPLE_LICENSE\",\"url\":\"https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/APPLE_LICENSE\",\"bytes\":20108,\"sha256\":\"212846e0145aa50fb3a5aef254a370311a93acf6c1e792e47e0068d64c8c3885\",\"blob\":\"71fe6fd79ce1fcf95157b4627fd864de0ae17897\",\"role\":\"public ABI declaration/evidence reference only; not a linked provider\"},{\"name\":\"reference-metal-rs-LICENSE-MIT\",\"url\":\"https://raw.githubusercontent.com/gfx-rs/metal-rs/e47bc888d3837f85ea8b01c9e66ccf73236293b9/LICENSE-MIT\",\"bytes\":1071,\"sha256\":\"0621878e61f0d0fda054bcbe02df75192c28bde1ecc8289cbd86aeba2dd72720\",\"blob\":\"25597d5838fa4cd7ff5c3c2bb1d1b4c3731eda7f\",\"role\":\"public ABI declaration/evidence reference only; not a linked provider\"},{\"name\":\"reference-libs-base-COPYING.LIB\",\"url\":\"https://raw.githubusercontent.com/gnustep/libs-base/09bf5dc2c0b648f27c52a601f30033e06feb2b99/COPYING.LIB\",\"bytes\":26403,\"sha256\":\"8f4ad2e1aee681bf71f36a76e4d6a383260b27c748042879322293a414bc51e5\",\"blob\":\"ed94820bd258e972386519e6ad9c640321dc815a\",\"role\":\"public ABI declaration/evidence reference only; not a linked provider\"},{\"name\":\"reference-metal-rs-LICENSE-APACHE\",\"url\":\"https://raw.githubusercontent.com/gfx-rs/metal-rs/e47bc888d3837f85ea8b01c9e66ccf73236293b9/LICENSE-APACHE\",\"bytes\":10847,\"sha256\":\"a60eea817514531668d7e00765731449fe14d059d3249e0bc93b36de45f759f2\",\"blob\":\"16fe87b06e802f094b3fbb0894b137bca2b16ef1\",\"role\":\"public ABI declaration/evidence reference only; not a linked provider\"},{\"name\":\"isim-LICENSE\",\"url\":\"https://raw.githubusercontent.com/kolabs-dev/isim/a9d8a1b82ef570e925c3d950706c8e8447f59a91/LICENSE\",\"bytes\":11358,\"sha256\":\"cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30\",\"role\":\"actual modified public compatibility inline/header source\"},{\"name\":\"isim-NOTICE\",\"url\":\"https://raw.githubusercontent.com/kolabs-dev/isim/a9d8a1b82ef570e925c3d950706c8e8447f59a91/NOTICE\",\"bytes\":675,\"sha256\":\"b2b5315151e1dc3405f02502dcaa1ec5efff0f5931df4146f577733fa6272544\",\"role\":\"isim attribution\"},{\"name\":\"Swift-LICENSE\",\"url\":\"https://raw.githubusercontent.com/swiftlang/swift/51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2/LICENSE.txt\",\"bytes\":11751,\"sha256\":\"770af8291f708538d8ff885a0bbc4e045cd700531741c4f99528d435c14d7f55\",\"role\":\"actual source-built SwiftCompatibility56 and generated native profile\"},{\"name\":\"LLVM-compiler-rt-LICENSE\",\"url\":\"https://raw.githubusercontent.com/llvm/llvm-project/80743bd43fd5b38fedc503308e7a652e23d3ec93/compiler-rt/LICENSE.TXT\",\"bytes\":16708,\"sha256\":\"1a8f1058753f1ba890de984e48f0242a3a5c29a6a8f2ed9fd813f36985387e8d\",\"role\":\"actual source-built LLVM compiler-rt availability supplement\"},{\"name\":\"spirv2air-LICENSE\",\"url\":\"https://raw.githubusercontent.com/xenios-jp/spirv2air/b8075d8e5ed43f5f0f4c2554629226daffb13370/LICENSE\",\"bytes\":1505,\"sha256\":\"f39763d661e9c51fdbef4371d100c2c6e82225a5e8ad453f52ca50342cd5db9f\",\"role\":\"actual source-derived shader translation; compiler itself not distributed\"}]")
for r in notice_rows:
 b=get_url(r['url'],r['bytes'],r['sha256']);verify_text(b);name='licenses/'+r['name'];notices[name]=b;notice_index.append(dict(r,name=name))
# Verified actual converter license from the selected old shader producer, independent copy matches upstream pin.
shader,shader_src=grab(18382895916,53091937768,'28369b6e8d34bbe4d34307e9eae36210c1dd10dc',513607,'448510254983698acf79b307d7bbd11d6829a156fbe6a1bbff906300a2676c9c')
for n in ['entity-converter-LICENSE.txt','family51-converter-LICENSE.txt','family54-converter-LICENSE.txt','framebuffer-converter-LICENSE.txt']:assert shader.read(n)==notices['licenses/spirv2air-LICENSE']
# Preserve actual aggregate copyright/licensing and public-source modified files/source locations.
notices['SOURCE-AND-MODIFICATION-NOTICES.md']=b"""# Flutter 3.47.9 experimental Linux source profiles
Exact upstream Flutter tree https://github.com/flutter/flutter/tree/89c39edfdfae2949f6806e4a315c0c08522238b7 (Dart 416e33b0ffaef062a60ec966bb8c82ed2b83f128 and source pins recorded in DEPS).
Official aggregate licenses are taken only from the exact old sky_engine/LICENSE. No stock Engine binary or SDK is distributed.
Additional linked/inline source: isim Apache-2.0 source release v0.36.0 (https://github.com/kolabs-dev/isim/tree/a9d8a1b82ef570e925c3d950706c8e8447f59a91), modified compatibility headers and inline geometry/logging helpers; exact source/patch receipts and scripts live in the lab repository at https://github.com/CaiJingLong/ios-ci-linux-lab/tree/ffbd115c93a0c00687835b2821206e17f160287e and https://github.com/CaiJingLong/ios-ci-linux-lab/tree/1424d537746da8081d6347dbda851f2a64733112. Copyright 2026 Kevin Oliveira; see isim NOTICE.
Swift source-built Compatibility56 archive uses Swift Apache-2.0 with Runtime Library Exception, source https://github.com/swiftlang/swift/tree/51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2, actual public profile and availability adaptation source https://github.com/CaiJingLong/ios-ci-linux-lab/tree/768d873d93a903e64639577bfeef9e5c5134d623.
LLVM compiler-rt real supplementary availability object uses LLVM source at https://github.com/llvm/llvm-project/tree/80743bd43fd5b38fedc503308e7a652e23d3ec93/compiler-rt; lab source profile https://github.com/CaiJingLong/ios-ci-linux-lab/tree/2f8d98182ca0746355ed7f137aaaf7e0fc8a08a5.
Source-derived shader payloads, not Apple stock AIR: spirv2air BSD source converter https://github.com/xenios-jp/spirv2air/tree/b8075d8e5ed43f5f0f4c2554629226daffb13370; actual source generation patches https://github.com/CaiJingLong/ios-ci-linux-lab/tree/28369b6e8d34bbe4d34307e9eae36210c1dd10dc. The independent validator metal2vulkan (https://github.com/steelbrain/metal2vulkan/tree/1273da017d3c735e3e6041a058029a5c9190a8bc) is a separate build-time/test utility, not linked or distributed here.
Public declaration and ABI evidence only (not distributed provider bodies): Apple OSS CoreFoundation, XNU, objc4, AvailabilityVersions https://github.com/apple-oss-distributions/AvailabilityVersions/tree/149b1777f3e8c2133042d8e188f72e3adf6a7110, libpthread https://github.com/apple-oss-distributions/libpthread/tree/42d026df5b07825070f60134b980a1ec2552dfee, GNUstep Foundation headers, metal-rs and MacTypes-sys https://github.com/burtonageo/MacTypes-sys/tree/31b0f6bef264fe1475af5a19ed2d32ed34bf4a16. These public sources establish factual declaration/interface details; no Apple proprietary SDK or OS, no copied Apple library bodies, and no GNUstep runtime is distributed. See license/reference source index and complete source-profile repository scripts.
This is an experimental, independently compiled native/modified source profile, not an official Flutter distribution, not a replacement SDK. It is unsigned and not proven on physical GPU/device; private runtime API use may prevent safe production/App Store use.
"""
notices['NOTICE-SOURCES.json']=json_bytes({'sources':notice_index,'shader_converter_license_verified_in_actual_source_producer':shader_src})
notice_file=root/'THIRD-PARTY-NOTICES.zip';notice_members=outzip(notice_file,notices)

print('NOTICE_PREFLIGHT',notice_file.stat().st_size,hfile(notice_file),notice_file,flush=True)
