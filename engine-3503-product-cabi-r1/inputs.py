"""Coherent 3.50.3 PRODUCT hybrid strict diagnostic.
Only actual rehydrated prior unchanged native/IR objects and latest verified
source-port corrections; new PRODUCT604 replace all affected AOT/IO rows.
Provider projections are exact prior observed link-interface metadata, no SDK.
"""
import collections,concurrent.futures,hashlib,io,json,pathlib,posixpath,re,shutil,struct,subprocess,sys,tarfile,zipfile,os,base64
cfg=json.loads(pathlib.Path(sys.argv[1]).read_text());work,out,tools=map(pathlib.Path,sys.argv[2:]);work=work.resolve();out=out.resolve();tools=tools.resolve();work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def write(name,v):(out/name).write_text(json.dumps(v,indent=2)+'\n')
def check(b,digest,size=None):
 assert re.fullmatch(r'[0-9a-f]{64}',digest) and sha(b)==digest and (size is None or len(b)==size),(digest,sha(b),size,len(b))
 return b
base='https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/'
cache='lab-engine-v3.50.3-pure-linux-build-cache-r1';native='lab-engine-v3.50.3-pure-linux-native-objects-r1'
def get(tag,name,size,digest):
 p=work/name
 subprocess.run(['curl','-fLsS','--retry','2','--max-time','300',base+tag+'/'+name,'-o',str(p)],check=True)
 b=check(p.read_bytes(),digest,size)
 print('PUBLIC_EXACT_INPUT',name,len(b),flush=True)
 return b
def art(aid,size,digest):
 p=work/('artifact-'+str(aid)+'.zip')
 with p.open('wb') as f:subprocess.run(['gh','api',f'repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{aid}/zip'],stdout=f,check=True,timeout=300)
 b=check(p.read_bytes(),digest,size);z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None
 print('ACTION_EXACT_INPUT',aid,len(b),flush=True);return z
def safe(n):
 p=pathlib.PurePosixPath(n);assert not p.is_absolute() and '..' not in p.parts
 return n
def materialize(n,b,registry,origin):
 safe(n);assert n not in registry
 digest=sha(b);p=work/'input-objects'/(digest+'.o');p.parent.mkdir(exist_ok=True)
 if p.exists():assert sha(p.read_bytes())==digest
 else:p.write_bytes(b)
 if b[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b'):kind='ir'
 elif b[:8]==b'!<arch>\n':kind='archive'
 else:
  assert len(b)>=32 and struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1,(n,b[:8])
  kind='native'
 registry[n]={'path':p,'sha256':digest,'bytes':len(b),'kind':kind,'origin':origin}
 return registry[n]
# Verify published PRODUCT stage and all fresh RSP/member archives.
stage=get(*cfg['stage'])
with tarfile.open(fileobj=io.BytesIO(stage)) as t:
 assert len(t.getmembers())==50
 sm=json.load(t.extractfile('stage-manifest.json'));assert sm['objects']==495 and sm['payloads_changed']==157
 for n,v in sm['files'].items():check(t.extractfile(n).read(),v['sha256'],v['bytes'])
 aot=json.load(t.extractfile('stage/product-closure-receipt.json'));rsp=json.load(t.extractfile('stage/product-rsp-census.json'));archives=json.load(t.extractfile('stage/original-link-archives.json'))
 direct_raw=t.extractfile('stage/libFlutter.dylib.rsp.exact-in_newline').read();assert sha(direct_raw)==rsp['direct_ordered_filelist_sha256']=='1110718fc92542ab767e3270c63e6470f8834eaeeebd56af126bdb0fbad80c2a'
 aotraw=t.extractfile('stage/dart-aot-target-objects-and-archives.tar.gz').read();check(aotraw,aot['package_sha256'],aot['package_bytes'])
product={}
with tarfile.open(fileobj=io.BytesIO(aotraw)) as t:
 assert len(t.getmembers())==501
 for x in aot['all_object_receipts']:
  n=x['target'];b=check(t.extractfile(n).read(),x['product_raw_sha256'],x['bytes']);materialize(n,b,product,'verified PRODUCT Dart AOT published stage')
 aot_archive=aot['archives'][0];aot_archive_bytes=check(t.extractfile(aot_archive['path']).read(),aot_archive['sha256'])
assert len(product)==495
# Exact disjoint IO99+8+1+1. Do not import any old VM/IO object.
for aid,size,digest,inner_digest,count in cfg['io']:
 z=art(aid,size,digest);m=json.loads(z.read('product-io-receipt.json'));assert m['verified']==count and len(m['objects'])==count and not m['invalid']
 b=check(z.read('product-io-targets.tar.gz'),inner_digest)
 with tarfile.open(fileobj=io.BytesIO(b)) as t:
  for x in m['objects']:
   n=x['target'];materialize(n,check(t.extractfile(n).read(),x['sha256'],x['bytes']),product,'verified PRODUCT IO artifact '+str(aid))
assert len(product)==604 and set(product)-{x['target'] for x in aot['all_object_receipts']}==set(aot['remaining_changed_framework_targets'])
assert sum(v['kind']=='ir' for v in product.values())==603 and sum(v['kind']=='native' for v in product.values())==1

# Scan all actual new product rows for exact measured missing C ABI names.
bad={'__Z12gettimeofdayP7timevalPv':'_gettimeofday','__Z4openPKciz':'_open','__Z5fcntliiz':'_fcntl','__Z6utimesPKcPK7timeval':'_utimes','_realpath':'_realpath$DARWIN_EXTSN'}
def sym(p):
 d={}
 for l in subprocess.check_output([str(tools/'llvm-nm'),'--format=posix','--extern-only',str(p)],text=True).splitlines():
  a=l.split()
  if len(a)>=2:d[a[0]]=a[1]
 return d
def scan(v):
 return {n:s for n,s in sym(v['path']).items() if n in bad and s.upper()=='U'}
rows={n:x for n,v in product.items() if (x:=scan(v))}
write('product-cabi-raw-scan.json',rows)
print('EXACT_WRONG_PRODUCT_ROWS',rows,flush=True)
# Retrieve one prior ICU exact selected object from canonical cache.
c=json.loads(get(cache,'current-cache-canonical-target-map.json',3579437,'effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d'))
icu='obj/flutter/third_party/icu/source/common/icuuc.umapfile.o';h='421ea6191d3b5a1f2e83c611062c64c5cc8d4c374597e14c722e2550e6ed3f5f'
for item in c['original_shards']:
 if not item['essential']:continue
 z=zipfile.ZipFile(io.BytesIO(get(cache,item['asset'],item['zip_bytes'],item['zip_sha256'])))
 with tarfile.open(fileobj=io.BytesIO(check(z.read('verified-retained-link-inputs.tar.gz'),item['inner_sha256']))) as t:
  for x in t:
   if x.isfile() and pathlib.PurePosixPath(x.name).name.split('.')[0]==h:
    materialize(icu,check(t.extractfile(x).read(),h),product,'exact previous ICU selected');break
 if icu in product:break
if icu not in product:
 for name,size,digest in [('current-cache-canonical-fallback-objects.tar.gz',37051872,'7886650af461c8ca26cad0ac32bdacb35972d2cfcb7e3280f3bb2756cd85ddf2'),('pure-linux-selected-native-objects.tar.gz',22540616,'95fcec3d94cd95ce78f177b7394cb42e6e86629e1fee6d3bd6d05a5bcdd6831d')]:
  b=get(cache if name.startswith('current') else native,name,size,digest)
  with tarfile.open(fileobj=io.BytesIO(b)) as t:
   for x in t:
    if x.isfile() and pathlib.PurePosixPath(x.name).name.split('.')[0]==h:
     materialize(icu,check(t.extractfile(x).read(),h),product,'exact previous ICU selected '+name);break
  if icu in product:break
assert icu in product
rows[icu]=scan(product[icu]);assert rows[icu]
expected={icu,'obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.os_macos.o','obj/flutter/third_party/dart/runtime/bin/libdart_builtin.file_macos.o','obj/flutter/third_party/dart/runtime/bin/libdart_builtin.fdutils_macos.o'}
write('product-cabi-raw-scan.json',rows);assert expected<=set(rows),rows
receipt={n:{k:v for k,v in product[n].items() if k!='path'}|{'path':str(product[n]['path']),'bad_symbols':rows[n]} for n in sorted(expected)}
write('product-cabi-inputs.json',receipt)
