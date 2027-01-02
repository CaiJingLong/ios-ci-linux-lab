
import pathlib,hashlib,json,shlex,sys,struct,subprocess,tarfile,re
mode,o,b,t=sys.argv[1:];out,build,tools=map(pathlib.Path,[o,b,t]);sha=lambda x:hashlib.sha256(x).hexdigest()
cfg=json.loads((out/'product-cabi-inputs.json').read_text())
bad={'__Z12gettimeofdayP7timevalPv':'_gettimeofday','__Z4openPKciz':'_open','__Z5fcntliiz':'_fcntl','__Z6utimesPKcPK7timeval':'_utimes','_realpath':'_realpath$DARWIN_EXTSN'}
def cmds(p):
 d={}
 for l in p.read_text().splitlines():
  try:a=shlex.split(l)
  except ValueError:continue
  if '-o' in a and '-c' in a:d[a[a.index('-o')+1]]=(l,a)
 return d
f=cmds(out/'product-framework-commands.txt');c=cmds(out/'product-cabi-commands.txt')
rows={}
for n in sorted(cfg):
 line,a=c[n];assert c[n]==f[n];src=(build/a[a.index('-c')+1]).resolve();assert src.is_file()
 repo=subprocess.check_output(['git','-C',str(src.parent),'rev-parse','--show-toplevel'],text=True).strip()
 pin=subprocess.check_output(['git','-C',repo,'rev-parse','HEAD'],text=True).strip()
 rel=str(src.relative_to(repo));prior=subprocess.check_output(['git','-C',repo,'show','HEAD:'+rel])
 assert prior==src.read_bytes(),n
 if 'dart/' in n:assert '-DPRODUCT' in a and pin=='a1c36d80a694895d4174b7229251261d7d524d2d'
 rows[n]={'source_sha256':sha(prior),'source_pin':pin,'source':rel,'command_sha256':sha(line.encode()),'defines':[x for x in a if x.startswith('-D')]}
def write(name,v):(out/name).write_text(json.dumps(v,indent=2)+'\n')
if mode=='preflight':write('cabi-preflight.json',rows);sys.exit(0)
assert mode=='final' and rows==json.loads((out/'cabi-preflight.json').read_text())
def nm(p):
 d={}
 for l in subprocess.check_output([str(tools/'llvm-nm'),'--format=posix','--extern-only',str(p)],text=True).splitlines():
  a=l.split()
  if len(a)>=2:d[a[0]]=a[1]
 return d
def native(p,dest):
 data=p.read_bytes()
 if data[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b'):
  subprocess.run([str(tools/'clang'),'-target','arm64-apple-ios15.0','-Werror=override-module','-c','-x','ir',str(p),'-o',str(dest)],check=True)
 else:dest.write_bytes(data)
 b=dest.read_bytes();assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1
 off=32;plats=[]
 for i in range(struct.unpack_from('<I',b,16)[0]):
  lc,z=struct.unpack_from('<II',b,off)
  if lc==0x32:plats.append(struct.unpack_from('<II',b,off+8))
  off+=z
 assert plats==[(2,0xf0000)],plats
 return b
def delta(old,new):
 rem=set(old)-set(new);add=set(new)-set(old);changed={k for k in set(old)&set(new) if old[k]!=new[k]}
 assert rem and rem<=bad.keys() and all(old[k].upper()=='U' for k in rem),(rem,add)
 assert all(bad[k] in new and new[bad[k]].upper()=='U' for k in rem)
 assert add<={bad[k] for k in rem} and not changed,(rem,add,changed)
 assert not (set(new)&bad.keys()),(set(new)&bad.keys())
 return {'removed':sorted(rem),'added':sorted(add),'common_type_changed':sorted(changed),'all_other_external_symbols_same':True}
result=[]
for i,n in enumerate(sorted(cfg)):
 old=pathlib.Path(cfg[n]['path']);assert sha(old.read_bytes())==cfg[n]['sha256']
 new=build/n;assert new.is_file()
 op=out/('old-native-'+str(i)+'.o');np=out/('new-native-'+str(i)+'.o')
 ob=native(old,op);nb=native(new,np)
 d=delta(nm(op),nm(np));raw=None
 if cfg[n]['kind']=='ir':raw=delta(nm(old),nm(new))
 result.append({'target':n,'old_raw_sha256':cfg[n]['sha256'],'new_raw_sha256':sha(new.read_bytes()),'new_raw_bytes':new.stat().st_size,'old_native_sha256':sha(ob),'new_native_sha256':sha(nb),'native_delta':d,'raw_delta':raw,'native_member':'native/'+n,**rows[n]})
 op.unlink()
m={'verified':len(result),'objects':result,'scope':'two exact dormant source TUs; public declaration-only corrections; no Engine link or SDK files','all_other_external_symbols_same':True}
write('cabi-receipt.json',m)
with tarfile.open(out/'cabi-objects.tar.gz','w:gz',compresslevel=1) as z:
 for i,r in enumerate(result):
  z.add(build/r['target'],arcname=r['target'],recursive=False)
  p=out/('new-native-'+str(i)+'.o');z.add(p,arcname=r['native_member'],recursive=False);p.unlink()
 z.add(out/'cabi-receipt.json',arcname='cabi-receipt.json')
print('EXACT_CABI_OBJECTS_VERIFIED',len(result),flush=True)
