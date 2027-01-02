import pathlib,hashlib,json,shlex,sys,struct,subprocess,tarfile,tempfile,re
mode,config,out,*args=sys.argv[1:]
cfg=json.loads(pathlib.Path(config).read_text());out=pathlib.Path(out)
sha=lambda b:hashlib.sha256(b).hexdigest()
targets=list(cfg)
assert len(targets)==len(set(targets))==1
def cmds(p):
 d={}
 for l in p.read_text().splitlines():
  try:a=shlex.split(l)
  except ValueError:
   if ' -c ' in l and ' -o ' in l:raise
   continue
  if '-o' not in a or '-c' not in a:continue
  n=a[a.index('-o')+1]
  if not n.endswith('.o'):continue
  d[n]={'sha256':sha(l.encode()),'defines':[x for x in a if x.startswith('-D')],'source':a[a.index('-c')+1]}
 return d
f=cmds(out/'product-framework-commands.txt');io=cmds(out/'product-io-commands.txt')
assert all(f[n]==io[n] for n in targets)
assert sum('-DPRODUCT' in io[n]['defines'] for n in targets)==len(targets)
assert all('-DSUPPORT_PERFETTO' not in io[n]['defines'] and '-DDART_SHARED_LIB' not in io[n]['defines'] for n in targets)
build=pathlib.Path(args[0]);assert build.is_dir()
if mode=='preflight':
 rows=[]
 for n in targets:
  p=build/io[n]['source'];assert p.is_file(),p
  assert io[n]['sha256']==cfg[n]['command_sha256'] and sha(p.read_bytes())==cfg[n]['source_sha256'],n
  rows.append({'target':n,'command':io[n],'source_sha256':sha(p.read_bytes())})
 (out/'product-io-preflight.json').write_text(json.dumps({'requested':len(targets),'extra_compile_rows':sorted(set(io)-set(targets)),'rows':rows},indent=2)+'\n')
 print('Product IO source rows',len(rows),'actual prerequisite compilation rows',len(set(io)-set(targets)),flush=True)
 sys.exit(0)
assert mode=='final'
clang=args[1];receipt=[];missing=[];invalid=[]
for n in targets:
 p=build/n
 if not p.is_file():missing.append(n);continue
 b=p.read_bytes()
 if b[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b'):
  with tempfile.TemporaryDirectory() as tmp:
   ll=pathlib.Path(tmp)/'o.ll'
   proc=subprocess.run([clang,'-target','arm64-apple-ios15.0','-Werror=override-module','-S','-emit-llvm','-x','ir',str(p),'-o',str(ll)],capture_output=True)
   if proc.returncode or not re.search(r'(?m)^target triple = "arm64-apple-ios15\.0\.0"$',ll.read_text()):
    invalid.append({'target':n,'error':proc.stderr.decode(errors='replace')});continue
  kind='llvm-bitcode-arm64-ios15'
 elif len(b)>=32 and struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1:
  off=32;platform=None
  for i in range(struct.unpack_from('<I',b,16)[0]):
   cmd,size=struct.unpack_from('<II',b,off);assert size>=8
   if cmd==0x32:platform=struct.unpack_from('<II',b,off+8)
   off+=size
  if platform!=(2,0xf0000):invalid.append({'target':n,'error':str(platform)});continue
  kind='native-macho-arm64-ios15'
 else:invalid.append({'target':n,'error':'invalid object magic'});continue
 nm=subprocess.check_output([str(pathlib.Path(clang).with_name('llvm-nm')),'--undefined-only',str(p)],text=True)
 syms={line.split()[-1] for line in nm.splitlines() if line.strip()}
 if 'security_context' in n:
  expected={'_SecCertificateCreateWithData','_SecPolicyCreateSSL','_SecTrustCreateWithCertificates','_SecTrustSetAnchorCertificates','_SecTrustSetAnchorCertificatesOnly','_SecTrustGetTrustResult'}
 else:
  expected={'_pthread_create','_pthread_attr_init','_pthread_attr_setdetachstate','_pthread_attr_setstacksize','_pthread_attr_destroy','_pthread_setname_np'}
  assert not any('thread_self_trap' in v or 'mach_reply_port' in v or 'voucher' in v or 'purgable' in v for v in syms),syms
 assert expected<=syms,(n,expected-syms)
 (out/(pathlib.Path(n).name+'.undefined.txt')).write_text(nm)
 receipt.append({'target':n,'kind':kind,'bytes':len(b),'sha256':sha(b),'command_sha256':io[n]['sha256'],'actual_source_sha256':sha((build/io[n]['source']).read_bytes()),'source_modified':sha((build/io[n]['source']).read_bytes())!=cfg[n]['source_sha256']})
m={'requested':len(targets),'verified':len(receipt),'objects':receipt,'missing':missing,'invalid':invalid,'scope':'Selected PRODUCT IO source closure only, no Engine link; single failed target; prior exact public header/source profile and separate port receipt'}
manifest=out/'product-io-receipt.json';manifest.write_text(json.dumps(m,indent=2)+'\n')
if receipt:
 with tarfile.open(out/'product-io-targets.tar.gz','w:gz',compresslevel=1) as tar:
  for r in receipt:tar.add(build/r['target'],arcname=r['target'],recursive=False)
  tar.add(manifest,arcname=manifest.name)
print('PRODUCT_IO_VERIFIED',len(receipt),'missing',len(missing),'invalid',len(invalid),flush=True)
assert not missing and not invalid
