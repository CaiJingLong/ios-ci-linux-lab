import pathlib,sys,hashlib,json,urllib.request,concurrent.futures,tarfile,subprocess,shutil,os
P=pathlib.Path;payload,out,repo=map(P,sys.argv[1:])
sources=json.loads("[{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"APPLE_LICENSE\",\"blob\":\"fe81a60cae982c042a69f97623b427666c455093\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"bsd/sys/fcntl.h\",\"blob\":\"0fceed9045da36a4295fd318715b8bd06212164a\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"bsd/sys/ioctl.h\",\"blob\":\"b5482799a6c13be3d1b7b025a6efb8806cb61807\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"libkern/libkern/OSByteOrder.h\",\"blob\":\"63d67d449677ef1eb72874ae9400383fbcd7efb8\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"libkern/libkern/_OSByteOrder.h\",\"blob\":\"06232695d4c881e43bf1e15ead7da3ae7fe74a00\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"libkern/libkern/arm/_OSByteOrder.h\",\"blob\":\"ad76091822d358124cb5eaffaec30d2826e6ddb5\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"EXTERNAL_HEADERS/mach-o/loader.h\",\"blob\":\"4d1b930c3dcee476538d4cb022e3cffb2d3a50e2\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/arm/_structs.h\",\"blob\":\"2a34f2e66238b09888ed924ffda5ec3d7e125685\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"bsd/arm/_mcontext.h\",\"blob\":\"04a13202c5266863ee392fa89240390bf854675a\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"bsd/sys/_types/_ucontext.h\",\"blob\":\"2360422938667cf44cffea1636c56c033b78d0b1\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/arm/thread_status.h\",\"blob\":\"ed953235c2c6060cec4c3935c46e5c5cab660ed9\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/thread_status.h\",\"blob\":\"7ccb65d6a14864924ba7c4e136755c0a13738f5e\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/thread_act.defs\",\"blob\":\"fea4d9fea48c311588d2dbf6b433dcfd7beef5b8\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"bsd/sys/_types.h\",\"blob\":\"5aa02f270135bca45af4d073df9ca7279091ef6e\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"bsd/sys/_types/_useconds_t.h\",\"blob\":\"1b020a3bd2b306010e208db0cb5ed26dcfd01685\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/vm_map.defs\",\"blob\":\"ac18869a615719556a96dc3eae0dd76de961bf67\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/mach_types.h\",\"blob\":\"ac22c2751824472779c67bb8217b108e1111cd84\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/vm_inherit.h\",\"blob\":\"380f5207b8d798587317edaa053a3e6692938357\"},{\"repo\":\"apple-oss-distributions/xnu\",\"pin\":\"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea\",\"path\":\"osfmk/mach/memory_object_types.h\",\"blob\":\"319deb18ee0f4737051eb2c33dd23148b6eaf543\"},{\"repo\":\"apple-oss-distributions/AvailabilityVersions\",\"pin\":\"149b1777f3e8c2133042d8e188f72e3adf6a7110\",\"path\":\"templates/AvailabilityMacros.h\",\"blob\":\"37fed18a4a2c5a86b0ea1e4991b8325be034064b\"},{\"repo\":\"apple-oss-distributions/AvailabilityVersions\",\"pin\":\"149b1777f3e8c2133042d8e188f72e3adf6a7110\",\"path\":\"templates/AvailabilityVersions.h\",\"blob\":\"aa657d1990b21abddcefac9e8fc3df4fe01c7940\"},{\"repo\":\"kolabs-dev/isim\",\"pin\":\"a9d8a1b82ef570e925c3d950706c8e8447f59a91\",\"path\":\"LICENSE\",\"blob\":\"d645695673349e3947e8e5ae42332d0ac3164cd7\"},{\"repo\":\"kolabs-dev/isim\",\"pin\":\"a9d8a1b82ef570e925c3d950706c8e8447f59a91\",\"path\":\"NOTICE\",\"blob\":\"30e12710d5b226e67495ed5162c81abb8b274574\"},{\"repo\":\"apple-oss-distributions/libpthread\",\"pin\":\"42d026df5b07825070f60134b980a1ec2552dfee\",\"path\":\"include/pthread/pthread.h\",\"blob\":\"5cc8ada7844753fbc53cb9a1b367f902acb0b676\"},{\"repo\":\"apple-oss-distributions/Libc\",\"pin\":\"71bbe350ab79eef58113991d817ccc6165061a64\",\"path\":\"APPLE_LICENSE\",\"blob\":\"fe81a60cae982c042a69f97623b427666c455093\"},{\"repo\":\"apple-oss-distributions/Libc\",\"pin\":\"71bbe350ab79eef58113991d817ccc6165061a64\",\"path\":\"include/libgen.h\",\"blob\":\"d105f2980b46e2af2b67a0cc2f7b0ece27f71d8d\"},{\"repo\":\"apple-oss-distributions/Libc\",\"pin\":\"71bbe350ab79eef58113991d817ccc6165061a64\",\"path\":\"include/_time.h\",\"blob\":\"d4f7657c1120e6898602dc9dd7fc0cb7e7bbd3b6\"},{\"repo\":\"apple-oss-distributions/libplatform\",\"pin\":\"2512ffd8bb5c6caff3c8ea83331ab8a0adc820c3\",\"path\":\"LICENSE\",\"blob\":\"d645695673349e3947e8e5ae42332d0ac3164cd7\"},{\"repo\":\"apple-oss-distributions/libplatform\",\"pin\":\"2512ffd8bb5c6caff3c8ea83331ab8a0adc820c3\",\"path\":\"include/libkern/OSCacheControl.h\",\"blob\":\"44644770dc190fc471a3d1613b67d86d90d00d0e\"},{\"repo\":\"apple-oss-distributions/Libinfo\",\"pin\":\"39b70c515baee5b609e7e91693edbd934b6845a1\",\"path\":\"APPLE_LICENSE\",\"blob\":\"84687a44be81dc263bd9d61bc5f7ec44a2bc097f\"},{\"repo\":\"apple-oss-distributions/Libinfo\",\"pin\":\"39b70c515baee5b609e7e91693edbd934b6845a1\",\"path\":\"lookup.subproj/grp.h\",\"blob\":\"0091ee44c77108ae33745e4bf809410ff4ff56da\"}]")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def fetch(s):
 link="https://raw.githubusercontent.com/"+s['repo']+'/'+s['pin']+'/'+s['path']
 b=urllib.request.urlopen(link,timeout=90).read();assert blob(b)==s['blob']
 p=payload/'notice-candidates/public-source-evidence'/s['repo']/s['pin']/s['path']
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 return {**s,'url':link,'bytes':len(b),'sha256':sha(p)}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:rec=list(ex.map(fetch,sources))
# No Apple proprietary SDK/binaries, no extracted isim headers, and no files for
# which a public source license was not confirmed. The unmarked availability
# generator is referenced by exact pin, not copied.
manifest=json.loads((payload/'notice-candidate-manifest.json').read_text())
false=[r for r in manifest if r['path']=='engine/src/flutter/ci/licenses_cpp.sh'];assert len(false)==1
(payload/'notice-candidates/engine/src/flutter/ci/licenses_cpp.sh').unlink()
manifest=[r for r in manifest if r not in false]
(payload/'notice-candidate-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
(payload/'notice-candidates/public-source-evidence/SOURCE_PINS.json').write_text(json.dumps(rec,indent=2)+'\n')
notes=repo/'engine-3479-product-stage-notices/NOTICE-README.md'
shutil.copyfile(notes,payload/'notice-candidates/NOTICE-README.md')
# Preserve explicit recipe from the exact stage producer checkout, own lab
# source only. No original Apple SDK, downloaded compatibility headers or
# compiler distribution is copied.
for f in ['scripts/adapt-engine-device-headers.py','scripts/adapt-dart-device-headers.py','scripts/verify-dart-device-header-abi.cpp','patches/dart-runtime-ios-port.patch','engine-3479-product-objects/prove-byteorder.py','engine-3479-product-aot-closure/build.sh','engine-3479-product-aot-closure/fetch-deps.py','engine-3479-product-aot-closure/compile.py']:
 p=payload/'recipe'/f;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(repo/f,p)
# All original payloads remain byte-exact. Package assets separately to
# simplify eventual publication. Do not invoke any release-creation API.
for i in range(4):
 f=payload/('lane-'+str(i))/'verified-product-aot.tar.zst'
 shutil.copyfile(f,out/('product-dart-aot-lane-'+str(i)+'.tar.zst'))
for k in ['raw','native']:shutil.copyfile(payload/('libdart_aotruntime.'+k+'.a'),out/('libdart_aotruntime.'+k+'.a'))
def pack(name,paths):
 tar=out/(name+'.tar')
 with tarfile.open(tar,"w") as f:
  for p in sorted(set(paths)):
   if not p.is_file():continue
   info=f.gettarinfo(str(p),arcname=str(p.relative_to(payload)));info.uid=info.gid=info.mtime=0;info.uname=info.gname=""
   with p.open('rb') as d:f.addfile(info,d)
 subprocess.run(['zstd','-3','-T2','-f',str(tar),'-o',str(out/(name+'.tar.zst'))],check=True);tar.unlink()
pack('product-dart-aot-controls',list((payload/'controls').rglob('*')))
pack('product-dart-aot-source-notices',list((payload/'notice-candidates').rglob('*'))+[payload/'notice-candidate-manifest.json']+list((payload/'recipe').rglob('*'))+[p for p in payload.glob('lane-*/source-port-total.diff')])
rec_paths=[p for p in payload.rglob('*') if p.is_file() and p.name not in ('verified-product-aot.tar.zst','libdart_aotruntime.raw.a','libdart_aotruntime.native.a','SHA256SUMS') and not any(q in p.relative_to(payload).parts for q in ('controls','notice-candidates','recipe'))]
pack('product-dart-aot-receipts',rec_paths)
shutil.copyfile(payload/'product-aot-union-receipt.json',out/'product-aot-union-receipt.json')
shutil.copyfile(notes,out/'README.md')
assets=[{'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(out.iterdir()) if p.is_file()]
(out/'release-asset-manifest.json').write_text(json.dumps({'proposed_tag':'lab-engine-v3.47.9-pure-linux-product-dart-aot-r1','published':False,'old_stage_artifact':18446945393,'source_receipts':len(rec),'assets':assets},indent=2)+'\n')
(out/'SHA256SUMS').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(out.iterdir()) if p.is_file()))
