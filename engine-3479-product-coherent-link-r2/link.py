import os,sys,pathlib,subprocess,json,hashlib,zipfile,io,gzip,tarfile,shutil,urllib.request,collections,concurrent.futures,struct,re,stat,posixpath,base64,types,time,signal,traceback
# Minimal LLVM bitstream target-triple reader; no compilation or private SDK needed.
# Format facts: LLVM BitCodeFormat.rst and LLVMBitCodes.h at 80743bd43fd5b38fedc503308e7a652e23d3ec93.
import struct,re
class Reader:
 def __init__(self,b):self.b=b;self.bit=0;self.end=len(b)*8
 def bits(self,n):
  assert 0<=n<=64 and self.bit+n<=self.end,"bitstream bounds"
  if n==0:return 0
  p=self.bit//8;k=self.bit%8;self.bit+=n
  return (int.from_bytes(self.b[p:p+(k+n+7)//8],'little')>>k)&((1<<n)-1)
 def vbr(self,n):
  assert 2<=n<=32
  out=shift=0
  while True:
   a=self.bits(n);out|=(a&((1<<(n-1))-1))<<shift
   if a>>(n-1)==0:return out
   shift+=n-1;assert shift<64,"bad VBR"
 def align32(self):self.bit=(self.bit+31)&~31;assert self.bit<=self.end
 def sub(self):
  bid=self.vbr(8);width=self.vbr(4);self.align32();words=self.bits(32);end=self.bit+words*32
  assert 2<=width<=32 and self.bit<end<=self.end,"invalid subblock"
  return bid,width,end
 def define(self):
  n=self.vbr(5);assert 1<=n<=128
  out=[]
  for i in range(n):
   if self.bits(1):out.append((0,self.vbr(8)));continue
   kind=self.bits(3);assert kind in (1,2,3,4,5)
   width=self.vbr(5) if kind in (1,2) else None
   if kind==1:assert 0<=width<=32
   if kind==2:assert 2<=width<=32
   out.append((kind,width))
  return out
 def val(self,op):
  kind,num=op
  if kind==0:return num
  if kind==1:return self.bits(num)
  if kind==2:return self.vbr(num)
  if kind==4:return ord('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._'[self.bits(6)])
  raise AssertionError("invalid scalar")
 def record(self,code,abbrevs):
  if code==3:
   c=self.vbr(6);n=self.vbr(6);assert n<=2_000_000
   return c,[self.vbr(6) for _ in range(n)]
  a=abbrevs[code-4];assert a and a[0][0] not in (3,5)
  c=self.val(a[0]);values=[];i=1
  while i<len(a):
   kind,width=a[i]
   if kind==3:
    n=self.vbr(6);assert n<=2_000_000 and i+2==len(a)
    values.extend(self.val(a[i+1]) for _ in range(n));i+=2
   elif kind==5:
    n=self.vbr(6);assert n<=len(self.b) and i+1==len(a)
    self.align32();start=self.bit//8;self.bit+=8*n;assert self.bit<=self.end
    values.extend(self.b[start:start+n]);self.align32();i+=1
   else:values.append(self.val(a[i]));i+=1
  return c,values
def bitcode_triple(blob):
 if blob[:4]==b'\xde\xc0\x17\x0b':
  assert len(blob)>=20
  magic,ver,offset,size,cpu=struct.unpack_from('<5I',blob)
  assert ver==0 and 20<=offset<=len(blob) and 4<=size<=len(blob)-offset
  b=blob[offset:offset+size]
 else:b=blob
 assert b[:4]==b'BC\xc0\xde',"bitcode magic mismatch"
 reader=Reader(b[4:]);tables={}
 def blockinfo(width,end):
  ab=[];bid=None
  while reader.bit<end:
   code=reader.bits(width)
   if code==0:reader.align32();break
   if code==1:_,_,e=reader.sub();assert e<=end;reader.bit=e;continue
   if code==2:
    assert bid is not None
    tables.setdefault(bid,[]).append(reader.define());continue
   c,v=reader.record(code,ab)
   if c==1:assert len(v)==1;bid=v[0]
  assert reader.bit<=end;reader.bit=end
 def module(width,end):
  ab=list(tables.get(8,[]))
  while reader.bit<end:
   code=reader.bits(width)
   if code==0:break
   if code==1:
    bid,w,e=reader.sub();assert e<=end
    if bid==0:blockinfo(w,e)
    else:reader.bit=e
    continue
   if code==2:ab.append(reader.define());continue
   c,v=reader.record(code,ab)
   if c==2:
    assert 0<len(v)<512 and all(0<=x<128 for x in v)
    triple=bytes(v).decode('ascii');return triple
  raise AssertionError('module has no actual target triple')
 while reader.bit<reader.end:
  code=reader.bits(2)
  if code==0:break
  assert code==1,'unexpected top-level LLVM record'
  bid,width,end=reader.sub()
  if bid==0:blockinfo(width,end)
  elif bid==8:return module(width,end)
  else:reader.bit=end
 raise AssertionError('LLVM module block missing')
def classify(blob):
 if blob[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b'):
  triple=bitcode_triple(blob);assert re.fullmatch(r'(arm64|aarch64)-apple-ios15(?:\.0){0,2}',triple),f'unexpected old iOS bitcode target {triple}'
  return {'kind':'llvm-bitcode','triple':triple,'magic':blob[:4].hex()}
 if blob[:4]==b'\xcf\xfa\xed\xfe':
  magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack_from('<8I',blob)
  assert cpu==0x100000c and typ==1 and 32+sz<=len(blob)
  o=32;platform=[]
  for _ in range(ncmd):
   cmd,n=struct.unpack_from('<II',blob,o);assert n>=8 and o+n<=32+sz
   if cmd==0x32:assert n>=24;platform.append(struct.unpack_from('<II',blob,o+8))
   elif cmd==0x25:assert n>=16;platform.append((2,struct.unpack_from('<I',blob,o+8)[0]))
   o+=n
  assert o==32+sz and platform==[(2,0x000f0000)],'non-IR raw Mach-O wrong platform/minimum'
  return {'kind':'native-mach-o-raw-alternative','triple':None,'magic':blob[:4].hex(),'platform':2,'min_os':'15.0'}
 raise AssertionError('distinct raw has unknown magic')

root=pathlib.Path(os.environ['RUNNER_TEMP'])/'old3479-product-coherent-link';root.mkdir()
out=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'lab-output/old3479-product-coherent-link';out.mkdir(parents=True)
repo='CaiJingLong/ios-ci-linux-lab';assert os.environ['GITHUB_REPOSITORY']==repo
prefix='https://github.com/'+repo+'/releases/download/'
rawtag='lab-engine-v3.47.9-pure-linux-raw-ir-r1';nativetag='lab-engine-v3.47.9-pure-linux-build-cache-r1';deptag='lab-engine-v3.47.9-pure-linux-dependency-libs-r1';validtag='lab-engine-v3.47.9-pure-linux-validation-r1';fwtag='lab-engine-v3.47.9-pure-linux-framework-r1'
def sha(b):return hashlib.sha256(b).hexdigest()
def hfile(p):
 h=hashlib.sha256();n=0
 with pathlib.Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b);n+=len(b)
 return h.hexdigest(),n
def req(ok,msg):assert ok,msg
def check(b,n,h):req(len(b)==n and sha(b)==h,'byte digest mismatch');return b
def dump(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def report(n,v):(out/n).write_bytes(dump(v))
def safe(n):req(n and not n.startswith('/') and '\\' not in n and '..' not in pathlib.PurePosixPath(n).parts,'unsafe relative path')
def path_at(base,n):
 safe(n);p=base/n;req(p.resolve().is_relative_to(base.resolve()),'path escapes');p.parent.mkdir(parents=True,exist_ok=True);return p
def getmem():
 d={}
 for l in pathlib.Path('/proc/meminfo').read_text().splitlines():
  k,v,*_=l.split();d[k.strip(':')]=int(v)*1024
 return {k:d[k] for k in ('MemTotal','MemAvailable')}
def fetch(x):
 label,url,size,digest=x;p=root/label
 subprocess.run(['curl','-fLsS','--retry','2','--max-time','600',url,'-o',str(p)],check=True)
 req(hfile(p)==(digest,size),'download exact SHA/size mismatch: '+label)
 print('EXACT_PUBLIC_INPUT',label,size,digest,flush=True)
 return label,p
source_specs=[
 ('native-stage.tar.zst',prefix+nativetag+'/old3479-verified-stage.tar.zst',209861294,'1f7b1194d2e787910a4b62a6302c7f7ba2a3b46025d681fc1111c7721e16d126'),
 ('snapshot-receipt.json',prefix+nativetag+'/snapshot-receipt.json',735984,'6c1216db28daa08de3b975ad238f796554daaaf6e64e66b33966dcc39959a855'),
 ('native-overlays.zip',prefix+nativetag+'/final-native-overlays-and-link-receipts.zip',1780075,'4f9bb9e78c9e9fab15d2ac37507ace7cb69c93f5571fdc8343ac138b60ef8c59'),
 ('dependency-libs.zip',prefix+deptag+'/ios-arm64-supplementary-source-built-libraries.zip',23700,'2c73d50c607c50cfd9302fafd7758ea365e72005be74a4029df09f365d237b6b'),
 ('strict-linux-facts.zip',prefix+validtag+'/strict-linux-facts.zip',32472,'1a47bb2a5109cdf58caf58422d0227f862ce3ebbc6b41e5cf5e6896d8e482ed2'),
 ('source-input-manifest.json',prefix+fwtag+'/source-input-manifest.json',25460,'39a41969488d87c6a4f778fb1adf327717139cc6a88b108cc8b5c7b97fcb84cd'),
 ('framework.tar.gz',prefix+fwtag+'/flutter-3.47.9-ios-arm64-linux-source-profile-diagnostic.tar.gz',5737747,'dee16d846278fbbebc9650dd6196309625279d46c7d5b2984af56845593a3121'),
 ('host-llvm23.zip','https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93',521383634,'2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09')]
aottag='lab-engine-v3.47.9-pure-linux-product-dart-aot-r1'
for f,n,h in [
 ('product-dart-aot-lane-0.tar.zst',29643024,'98d0d04d213af4d4e82b604800aab4f496b261a1481d490ae4be4b63e3214c3a'),
 ('product-dart-aot-lane-1.tar.zst',26171799,'95f1d7de7c3bd7496f3df0262d684924d459e88eb07c2afac4985e4b94d21b13'),
 ('product-dart-aot-lane-2.tar.zst',41954728,'34d1aa34205bc78afd67b90ed432db7230dea9a6e944fa40edc9d654f5c5413e'),
 ('product-dart-aot-lane-3.tar.zst',28281861,'1a4300b77ec0d7c739a996ce23b7e2a4480d1c5d2415e5b2ce7affac885d84e7'),
 ('product-dart-aot-controls.tar.zst',2111098,'2217fee5996c85cd2ac745ee6bafef087a7ffcc6aaed8e30e4849c2b031cd9a3'),
 ('product-dart-aot-receipts.tar.zst',267174,'b24656e97084c5a84b6b42bf4b005568b307f9939237dde3015e09cff6e06b13'),
 ('libdart_aotruntime.native.a',7212024,'65f9e09dae3bd64da653a2927a1ce0c38cb48a251dde4ef9f55bab3689b2e507'),
 ('product-aot-union-receipt.json',5153,'dc2d6527a4dfb01dac1ef6aa7cac6ce7d72e32a1930ace9e42f6de79a5302cdd')]:
 source_specs.append((f,prefix+aottag+'/'+f,n,h))
class HR:
 def __init__(self,f):self.f=f;self.n=0;self.h=hashlib.sha256()
 def read(self,n=-1):
  b=self.f.read(n);self.n+=len(b);self.h.update(b);return b
def stream_tar(path,rows,tarbytes,tarsha,callback):
 pr=subprocess.Popen(['zstd','-q','-dc',str(path)],stdout=subprocess.PIPE)
 rd=HR(pr.stdout);count=0
 with tarfile.open(fileobj=rd,mode='r|') as t:
  for m in t:
   r=rows[count];count+=1;safe(m.name);req(m.isfile() and m.name==r['path'] and m.size==r['bytes'],'archive exact member/order mismatch')
   if callback(m,r,t):pass
 while rd.read(1024*1024):pass
 req(pr.wait()==0 and count==len(rows) and (rd.h.hexdigest(),rd.n)==(tarsha,tarbytes),'archive inner tar exact hash/size/count')
def store_member(base,name,b,bytes_,digest):
 check(b,bytes_,digest);p=path_at(base,name);req(not p.exists(),'duplicate stage member');p.write_bytes(b);return p
def native_object(b):
 req(b[:4]==b'\xcf\xfa\xed\xfe','not Mach-O native slot')
 req(struct.unpack_from('<I',b,4)[0]==0x0100000c and struct.unpack_from('<I',b,12)[0]==1,'not arm64 MH_OBJECT')
def pinned_tools(arc):
 rootdir=root/'llvm';(rootdir/'bin').mkdir(parents=True);receipts={}
 with zipfile.ZipFile(arc) as z:
  req(len(z.namelist())==len(set(z.namelist())),'duplicate toolchain entry')
  def extract(member,seen=()):
   safe(member);req(member.startswith('bin/') and member not in seen and len(seen)<8,'unsafe host tool alias chain')
   m=z.getinfo(member);mode=(m.external_attr>>16)&0xffff;p=rootdir/member
   if stat.S_ISLNK(mode):
    target=z.read(m).decode('utf-8');safe(target);dest=posixpath.join(posixpath.dirname(member),target)
    real=extract(dest,seen+(member,))
    if not p.is_symlink():p.symlink_to(target)
    req(p.resolve()==real.resolve(),'host tool symlink mismatch');return real
   req(not m.is_dir() and stat.S_IFMT(mode) in (0,stat.S_IFREG),'host tool not regular')
   if not p.exists():
    with z.open(m) as a,p.open('wb') as b:shutil.copyfileobj(a,b)
    p.chmod(0o755)
   with z.open(m) as f:
    h=hashlib.sha256();n=0
    for b in iter(lambda:f.read(1024*1024),b''):h.update(b);n+=len(b)
   req(hfile(p)==(h.hexdigest(),n),'host executable bytes mismatch');return p
  for name in ('clang','ld64.lld','llvm-ar','llvm-ranlib','llvm-nm','llvm-objdump'):
   real=extract('bin/'+name);a=rootdir/'bin'/name;h,n=hfile(real);req(a.resolve()==real.resolve() and os.access(a,os.X_OK),'host tool alias/permission')
   receipts[name]={'path':str(a),'real':str(real),'sha256':h,'bytes':n}
 req(receipts['clang']['sha256']=='a50ded9e62bb90048748f46106e31bf57f3e5262c5ab93134db9d8f082e89c4b','pinned clang binary hash')
 for name in ('ld64.lld','llvm-ar','llvm-ranlib'):
  proc=subprocess.run(['ldd',receipts[name]['path']],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  req('not found' not in proc.stdout,'host tool missing runtime dependency')
 report('host-toolchain-receipt.json',{'archive_sha256':hfile(arc)[0],'archive_bytes':hfile(arc)[1],'host_only':True,'tools':receipts})
 return {n:r['path'] for n,r in receipts.items()}
def verify_archives(stage,ar,aar,raw=False):
 result=[]
 for x in aar:
  p=stage/x['path'];listing=subprocess.check_output([ar,'t',str(p)]).decode().splitlines()
  req(listing==x['listing'],'archive member order changed')
  members=[]
  for row in x['members']:
   b=subprocess.check_output([ar,'p',str(p),row['basename']])
   if raw:
    v=selected[row['target']];check(b,v['raw_bytes'],v['raw_sha256']);req(classify(b)['kind']=='llvm-bitcode','mixed archive member is not actual bitcode')
   else:check(b,row['native_bytes'],row['native_sha256']);native_object(b)
   members.append({'basename':row['basename'],'target':row['target'],'bytes':len(b),'sha256':sha(b)})
  h,n=hfile(p)
  if not raw:req((h,n)==(x['archive_sha256'],x['archive_bytes']),'native archive exact byte mismatch')
  result.append({'path':x['path'],'archive_sha256':h,'archive_bytes':n,'listing':listing,'members':members,'raw_bitcode_members':raw})
 return result
def need_raw(r,archive_members):
 t=r['target']
 return r['raw_decision']=='distinct-physical-raw' and t!=test and (t in archive_members or r['artifact_id']==18413861245 or r['receipt_source'] in ('final measured overlay from actual admitted final strict','explicit generated profile') or t.startswith(('obj/flutter/fml/','obj/third_party/abseil-cpp/','obj/flutter/third_party/libcxx/','obj/flutter/third_party/libcxxabi/')) or 'timeline_macos.o' in t)
def process_tree_rss(pgid):
 # Sum own started process group plus descendants; shared pages may be counted twice, conservatively.
 rows={}
 for d in pathlib.Path('/proc').iterdir():
  if not d.name.isdigit():continue
  try:
   txt=(d/'stat').read_text();fields=txt[txt.rfind(')')+2:].split();pid=int(d.name);ppid=int(fields[1]);group=int(fields[2]);rss=int((d/'statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
   rows[pid]=(ppid,group,rss)
  except (OSError,ValueError,IndexError):continue
 ids={pid for pid,(_,g,_) in rows.items() if g==pgid}
 while True:
  more={pid for pid,(parent,_,_) in rows.items() if parent in ids}-ids
  if not more:break
  ids|=more
 return sum(rows[p][2] for p in ids)
def run_link(label,stage,argv):
 memory=getmem();req(memory['MemAvailable']>=12_000_000_000,'insufficient actual host memory before controlled link')
 log=out/(label+'.stdout');err=out/(label+'.stderr');tim=out/(label+'.time.txt')
 t=time.monotonic();peak=0;guard=None
 with log.open('wb') as a,err.open('wb') as b:
  proc=subprocess.Popen(['/usr/bin/time','-v','-o',str(tim)]+argv,cwd=stage,stdout=a,stderr=b,start_new_session=True)
  while proc.poll() is None:
   rss=process_tree_rss(proc.pid);peak=max(peak,rss);elapsed=time.monotonic()-t
   if rss>12_000_000_000 or elapsed>600:
    guard='rss-12GB' if rss>12_000_000_000 else 'wall-600s'
    try:os.killpg(proc.pid,signal.SIGTERM)
    except ProcessLookupError:pass
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
     try:os.killpg(proc.pid,signal.SIGKILL)
     except ProcessLookupError:pass
    break
   time.sleep(.2)
  rc=proc.wait()
 elapsed=time.monotonic()-t;txt=err.read_text(errors='replace');u=sorted(set(re.findall(r'undefined symbol: ([^\r\n]+)',txt)))
 errors=[line for line in txt.splitlines() if 'error:' in line.lower() and 'undefined symbol:' not in line.lower()]
 metrics={'exit_code':rc,'elapsed_seconds':round(elapsed,3),'actual_sampled_process_tree_rss_peak_bytes':peak,'controlled_limit':guard,'memory_before':memory,'actual_unique_undefined':u,'actual_other_error_lines':errors,'actual_strict_undefined_error':True,'argv':argv}
 if tim.exists():
  matches=re.findall(r'Maximum resident set size \(kbytes\):\s*(\d+)',tim.read_text());metrics['time_v_maximum_rss_kib']=int(matches[-1]) if matches else None
 report(label+'.link-metrics.json',metrics);print('LINK_RESULT',label,json.dumps({k:v for k,v in metrics.items() if k!='argv'}),flush=True)
 return metrics
# Exact old public candidate inspector source from prior successful native link, no Apple SDK parsing.
pmod=types.ModuleType('planner');pmod.sha=sha;sys.modules['planner']=pmod
smod=types.ModuleType('strict_native');smod.require=req;smod.file_hash=hfile;sys.modules['strict_native']=smod
inspector=types.ModuleType('candidate_inspection');exec(compile("#!/usr/bin/env python3\n\"\"\"Inspect a successful diagnostic native dylib, not a framework/package/runtime proof.\"\"\"\nimport hashlib,mmap,pathlib,struct\nimport planner as p\nimport strict_native as s\n\nPRODUCTION_PAYLOADS={\n \"_impeller_entity_shaders_data\":(231339,\"4ac23e7de2dc4e55df8d636cce015c826baef497b910a87bbc1cc1b42da9b33f\"),\n \"_impeller_modern_shaders_data\":(20105,\"e94fe523376434cc27e5344252f07af2c7fadd6989aa369d8dcbd24a6246b919\"),\n \"_impeller_framebuffer_blend_shaders_data\":(10996,\"245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f\")}\nTEST_PAYLOAD={\"_impeller_compute_shaders_data\":(9450,\"6530b062bdca28d26a52e18b6523c790069f764bf24ef2e06cacef8fc39c8d77\")}\nCORE_CLASSES=[\"FlutterEngine\",\"FlutterViewController\",\"FlutterAppDelegate\",\"FlutterDartProject\",\"FlutterMethodChannel\",\n              \"FlutterBasicMessageChannel\",\"FlutterEventChannel\",\"FlutterEngineGroup\"]\ndef require(ok,msg):s.require(ok,msg)\ndef cstr(raw,off,stop):\n    require(0<=off<stop<=len(raw),\"string bounds\");end=raw.find(b\"\\0\",off,stop);require(end>=off,\"unterminated string\")\n    return raw[off:end].decode(\"utf-8\",\"backslashreplace\"),end+1\ndef uleb(raw,off,stop):\n    value=shift=0\n    while True:\n        require(off<stop and shift<70,\"invalid export trie ULEB\")\n        b=raw[off];off+=1;value|=(b&127)<<shift\n        if not b&128:return value,off\n        shift+=7\ndef exports_trie(raw):\n    stack=[(0,\"\",frozenset())];names=set();visited=0\n    while stack:\n        node,prefix,anc=stack.pop();require(0<=node<len(raw) and node not in anc,\"invalid export trie node/cycle\")\n        visited+=1;require(visited<=2_000_000,\"export trie traversal cap\")\n        size,pos=uleb(raw,node,len(raw));end=pos+size;require(end<len(raw),\"terminal exceeds trie\")\n        if size:\n            require(prefix and prefix not in names,\"duplicate/empty exported name\")\n            names.add(prefix)\n        count=raw[end];pos=end+1\n        for _ in range(count):\n            part,pos=cstr(raw,pos,len(raw));child,pos=uleb(raw,pos,len(raw));require(part and child<len(raw),\"invalid export trie edge\")\n            stack.append((child,prefix+part,anc|{node}))\n    return sorted(names)\ndef inspect_dylib(path,label,groups):\n    file=pathlib.Path(path);hh,nn=s.file_hash(file)\n    by_provider={n:key[1] for key,syms in groups.items() for n in syms}\n    with file.open(\"rb\") as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mm:\n        magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack_from(\"<8I\",mm)\n        require((magic,cpu,typ)==(0xfeedfacf,0x0100000c,6) and 32+sz<=len(mm),\"candidate not ARM64 MH_DYLIB\")\n        off=32;libraries=[];ids=[];platforms=[];sections=[];segments=[];symtabs=[];exports=[]\n        for _ in range(ncmd):\n            cmd,n=struct.unpack_from(\"<II\",mm,off);require(n>=8 and off+n<=32+sz,\"candidate load command extent\")\n            if cmd in (0xc,0x80000018,0x8000001f,0x80000023,0xd):\n                idx,ts,cv,compat=struct.unpack_from(\"<4I\",mm,off+8);name,_=cstr(mm,off+idx,off+n)\n                if cmd==0xd:ids.append(name)\n                else:libraries.append({\"ordinal\":len(libraries)+1,\"path\":name,\"load_command\":hex(cmd),\"current\":cv,\"compatibility\":compat})\n            if cmd==0x32:platforms.append(struct.unpack_from(\"<3I\",mm,off+8))\n            if cmd==0x2:symtabs.append(struct.unpack_from(\"<4I\",mm,off+8))\n            if cmd==0x80000033:exports.append(struct.unpack_from(\"<II\",mm,off+8))\n            if cmd in (0x22,0x80000022):\n                eo,es=struct.unpack_from(\"<II\",mm,off+40)\n                if es:exports.append((eo,es))\n            if cmd==0x19:\n                seg=bytes(mm[off+8:off+24]).split(b\"\\0\",1)[0].decode(\"ascii\",\"replace\");segments.append(seg)\n                count=struct.unpack_from(\"<I\",mm,off+64)[0];require(72+80*count<=n,\"candidate section table extent\")\n                for i in range(count):\n                    at=off+72+80*i;name=bytes(mm[at:at+16]).split(b\"\\0\",1)[0].decode(\"ascii\",\"replace\")\n                    addr,size,fo=struct.unpack_from(\"<QQI\",mm,at+32)\n                    sections.append({\"segment\":seg,\"section\":name,\"address\":addr,\"size\":size,\"file_offset\":fo})\n            off+=n\n        require(off==32+sz and ids==[\"@rpath/Flutter.framework/Flutter\"] and len(platforms)==1 and platforms[0][:2]==(2,0xf0000),\n                \"candidate actual install ID / iPhoneOS minimum mismatch\")\n        require(len(symtabs)==1 and len(set(exports))==1,\"candidate exact symtab/export trie missing/ambiguous\")\n        so,sc,st,ss=symtabs[0];require(so+16*sc<=len(mm) and st+ss<=len(mm),\"candidate nlist/string bounds\")\n        # Avoid reading whole dylib or large string table into Python.\n        undef=[];payload_symbols={}\n        for i in range(sc):\n            ix,nt,sect,desc,val=struct.unpack_from(\"<IBBHQ\",mm,so+i*16)\n            if nt&0xe0 or ix==0:continue\n            require(ix<ss,\"candidate symbol string offset\")\n            if nt&1 and nt&0xe==0 and val==0:\n                name,_=cstr(mm,st+ix,st+ss)\n                ordinal=(desc>>8)&255\n                undef.append({\"symbol\":name,\"ordinal\":ordinal,\"weak_reference\":bool(desc&0x40),\n                              \"provider\":libraries[ordinal-1][\"path\"] if 1<=ordinal<=len(libraries) else None})\n            elif nt&0xe==0xe and sect:\n                name,_=cstr(mm,st+ix,st+ss)\n                if name in PRODUCTION_PAYLOADS or name in TEST_PAYLOAD or name.endswith(\"_shaders_length\"):\n                    require(1<=sect<=len(sections),\"candidate payload section ordinal\")\n                    sec=sections[sect-1];addr=val-sec[\"address\"]\n                    if 0<=addr<sec[\"size\"] and sec[\"file_offset\"]+addr<len(mm):\n                        payload_symbols[name]=(sec[\"file_offset\"]+addr,sec[\"size\"]-addr)\n        (eo,es)=next(iter(set(exports)));require(0<es<=a_MAX_EXPORT_BYTES and eo+es<=len(mm),\"candidate export trie size out of bounds\")\n        exported=exports_trie(bytes(mm[eo:eo+es]))\n        missing_core=[n for n in CORE_CLASSES if \"_OBJC_CLASS_$_\"+n not in exported]\n        specials=[u for u in undef if u[\"provider\"] is None]\n        mismatches=[u for u in undef if u[\"symbol\"] in by_provider and u[\"provider\"]!=by_provider[u[\"symbol\"]]]\n        payloads={}\n        for n,(size,h) in {**PRODUCTION_PAYLOADS,**TEST_PAYLOAD}.items():\n            target=payload_symbols.get(n)\n            ok=False;method=None\n            if target and target[1]>=size and target[0]+size<=len(mm):\n                ok=p.sha(bytes(mm[target[0]:target[0]+size]))==h\n                if ok:method=\"actual_linked_nlist_section_address\"\n            if not ok:\n                # If symbol table stripped, exact payload bytes are independent\n                # evidence only, not proof of named reference. MTLB container\n                # has an exact measured start; hash candidate range.\n                pos=mm.find(b\"MTLB\")\n                while pos>=0 and pos+size<=len(mm):\n                    if p.sha(bytes(mm[pos:pos+size]))==h:ok=True;method=\"actual_exact_payload_bytes_without_symbol_binding\";break\n                    pos=mm.find(b\"MTLB\",pos+4)\n            length_name=n.removesuffix(\"_data\")+\"_length\";length_loc=payload_symbols.get(length_name)\n            length_match=bool(length_loc and length_loc[1]>=4 and struct.unpack_from(\"<I\",mm,length_loc[0])[0]==size)\n            payloads[n]={\"expected_bytes\":size,\"expected_sha256\":h,\"actual_payload_hash_match\":ok,\"method\":method,\n                         \"linked_length_symbol_matches\":length_match,\"test_only\":n in TEST_PAYLOAD}\n        return {\"native_sha256\":hh,\"native_bytes\":nn,\"cpu\":\"ARM64\",\"filetype\":\"MH_DYLIB\",\"install_name\":ids[0],\n                \"platform\":platforms[0][0],\"minimum\":platforms[0][1],\"diagnostic_sdk_field_not_actual_SDK\":platforms[0][2],\n                \"segments\":segments,\"actual_export_count\":len(exported),\"actual_export_trie_symbols\":exported,\n                \"public_core_class_check_missing\":missing_core,\"actual_loaded_dylibs\":libraries,\"actual_dynamic_imports\":undef,\n                \"actual_dynamic_import_count\":len(undef),\"actual_weak_dynamic_import_count\":sum(x[\"weak_reference\"] for x in undef),\n                \"special_or_unbound_ordinal_imports\":specials,\"dynamic_lookup_import_present\":any(x[\"ordinal\"]==0xfe for x in undef),\n                \"actual_provider_binding_mismatches\":mismatches,\"native_embedded_shader_payload_receipts\":payloads,\n                \"production_all_three_shader_payload_hashes_match\":all(payloads[n][\"actual_payload_hash_match\"] for n in PRODUCTION_PAYLOADS),\n                \"native_candidate_structural_core_ok\":not missing_core and not specials and not mismatches,\n                \"resource_scope\":\"native linked generated shader payloads only; external framework headers/modulemap/ICU/Info.plist assembly separate\",\n                \"framework_created\":False,\"actual_Apple_SDK_used\":False,\"device_runtime_verified\":False}\na_MAX_EXPORT_BYTES=64*1024*1024\n",'candidate_inspection','exec'),inspector.__dict__)
def inspect_output(binary,label,groups,required,baseline):
 m=inspector.inspect_dylib(binary,label,groups)
 exp=set(m['actual_export_trie_symbols']);missing=sorted(required-exp)
 m['required_public_export_count']=len(required);m['required_public_exports_missing']=missing
 prevexp=set(baseline['actual_export_trie_symbols']);m['native_baseline_export_delta']={'added':sorted(exp-prevexp),'removed':sorted(prevexp-exp)}
 old={(x['symbol'],x['provider'],x['ordinal'],x['weak_reference']) for x in baseline['actual_dynamic_imports']}
 new={(x['symbol'],x['provider'],x['ordinal'],x['weak_reference']) for x in m['actual_dynamic_imports']}
 m['native_baseline_import_delta']={'added':[list(x) for x in sorted(new-old,key=str)],'removed':[list(x) for x in sorted(old-new,key=str)]}
 m['production_shader_exact_named_bytes_and_lengths']=all(v['actual_payload_hash_match'] and v['linked_length_symbol_matches'] and v['method']=='actual_linked_nlist_section_address' for v in m['native_embedded_shader_payload_receipts'].values() if not v['test_only'])
 report(label+'.candidate-macho.json',m);return m
# Independently measured prior native mismatch was only 1798 absolute N_OSO debug paths,
# 32 bytes shorter each; exact code/data+all dyld/fixups were equal. Do not relax identity.
def normalized_native_control(b,pre):
 hdr=struct.unpack_from('<8I',b);req(hdr==(0xfeedfacf,0x100000c,0,6,32,5448,42991749,0),'native header changed')
 off=32;commands=[];sy=None
 for _ in range(hdr[4]):
  cmd,n=struct.unpack_from('<II',b,off);req(n>=8 and off+n<=32+hdr[5],'invalid native load command')
  d=bytearray(b[off:off+n]);commands.append((cmd,d));off+=n
  if cmd==2:sy=struct.unpack_from('<IIII',d,8)
 req(off==32+hdr[5] and sy==(10057952,155821,12556768,4473864),'unexpected exact native symtab')
 symoff,count,stroff,strsize=sy;st=b[stroff:stroff+strsize];req(len(b)==stroff+strsize and st.count(pre)==1798,'unexpected native N_OSO paths')
 nst=st.replace(pre,b'ROOT/');delta=len(st)-len(nst);normalized=bytearray(b[:32])
 for cmd,d in commands:
  if cmd==0x19 and d[8:24].rstrip(bytes([0]))==b'__LINKEDIT':
   for field in (32,48):
    value=struct.unpack_from('<Q',d,field)[0];struct.pack_into('<Q',d,field,value-delta)
  if cmd==2:struct.pack_into('<I',d,20,len(nst))
  if cmd==0x1b:d[8:24]=bytes(16)
  normalized.extend(d)
 span=b[32+hdr[5]:symoff];req(sha(span)=='0c9a287fea38d5dbeb6e3a6cb749ea503bf45a8eccc88e49d931803b429cd2a8','code/data/dyld bytes changed');normalized.extend(span)
 oso=0
 for i in range(count):
  ix,t,s,d,v=struct.unpack_from('<IBBHQ',b,symoff+i*16);name=st[ix:st.index(bytes([0]),ix)]
  if t==0x66:
   req(name.startswith(pre),'unexpected debug object path');name=name.replace(pre,b'ROOT/',1);oso+=1
  normalized.extend(struct.pack('<IBBHQ',len(name),t,s,d,v));normalized.extend(name)
 normalized.extend(nst);req(oso==1798 and sha(nst)=='15f64e94bda1fd201f36aefe66a5b2981f5170a5d8047478f8855c9d34361a75','normalized native string table changed')
 req(len(normalized)==25457958 and sha(normalized)=='262500788c62f899ba2bdc4a88b17b1146e499571de47e67961aea0ec5affdb9','normalized full native image changed')
 return {'normalized_image_sha256':sha(normalized),'normalized_string_table_sha256':sha(nst),'post_header_to_symoff_sha256':sha(span),'all_155821_ordered_nlist_records_match':True,'N_OSO_absolute_paths':oso,'original_size_delta_bytes':-57536,'only_changed_load_fields':['__LINKEDIT vmsize/filesize','LC_SYMTAB strsize','LC_UUID']}
def section_facts(path):
 b=path.read_bytes();hdr=struct.unpack_from('<8I',b);off=32;result={}
 for _ in range(hdr[4]):
  cmd,n=struct.unpack_from('<II',b,off);d=b[off:off+n];off+=n
  if cmd==0x19:
   seg=d[8:24].rstrip(bytes([0])).decode();ns=struct.unpack_from('<I',d,64)[0]
   for j in range(ns):
    s=d[72+j*80:72+(j+1)*80];name=s[:16].rstrip(bytes([0])).decode();addr,size,fo,al,ro,nr,fl,r1,r2,r3=struct.unpack_from('<QQIIIIIIII',s,32)
    req(fo==0 or fo+size<=len(b),'section bounds')
    result[seg+','+name]={'address':addr,'size':size,'file_offset':fo,'alignment':al,'flags':fl,'actual_bytes_sha256':sha(b[fo:fo+size]) if fo else None}
 return result
framing=types.ModuleType('framing');sys.modules['framing']=framing;exec(compile('#!/usr/bin/env python3\n"""Read-only baseline audit and fail-closed MTLB integration primitives.\nThis module never compiles shaders, links an engine, or purports to validate GPU runtime.\n"""\nimport dataclasses, hashlib, json, pathlib, struct, sys, zipfile\nENGINE="95122026668d749d712dbdb069255e7385e5029f"\nGEN_BLOB="53e1dfc56a73e0b990189325f08a09e4783f4fd9"\nBASE={\n "Entity":(18331725750,"b03a11db7256cdaeee19bd1b2c545e2a5708d05a44ac27811cd80210f5d5c8ea",578187,"entity",57,"d4b7676a2e8b4f3cd2b89e465015929873da5568dcf5479a120b2687e6660767"),\n "Modern":(18330114286,"db34ec2dcb2f61ee58b29a36c2fd95752c354549f9e482a9f0800d1cc118ba2b",145025,"modern",5,"0316044e6d74dcffdd6e720eb55ff47260ac366fabc5a85aef6a444bef0e393b"),\n "Framebuffer":(18331250033,"f6a2d4ad4063004f17c095f7295e5ec3f8d33e24f103cacdf54fbc415c1fc5ea",81166,"framebuffer_blend",2,"fc8398baaeca8880fb681d8bfdee945f52d222a399b1797e2937c74903116248")\n}\nMAGIC=b"MTLB\\x01\\x00\\x02\\x00\\x02\\x00"+bytes(6)\nMTAGS=(b"NAME",b"TYPE",b"HASH",b"MDSZ",b"OFFT",b"VERS")\ndef require(test,msg):\n if not test: raise ValueError(msg)\ndef sha(b):return hashlib.sha256(b).hexdigest()\ndef file_sha(p):\n with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()\ndef blob_sha(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\\0"+b).hexdigest()\ndef u64(n):return struct.pack("<Q",n)\ndef u32(n):return struct.pack("<I",n)\ndef read_zip(path,expected_sha,expected_size):\n require(path.is_file() and not path.is_symlink(),"not a regular pinned ZIP")\n require(path.stat().st_size==expected_size and expected_size<=128_000_000,"ZIP size")\n require(file_sha(path)==expected_sha,"ZIP digest")\n z=zipfile.ZipFile(path)\n infos=z.infolist()\n require(len(infos)==len({i.filename for i in infos}),"duplicate ZIP member")\n require(sum(i.file_size for i in infos)<=500_000_000,"expanded ZIP limit")\n require(all(not i.filename.startswith("/") and ".." not in pathlib.PurePosixPath(i.filename).parts for i in infos),"unsafe ZIP member")\n require(z.testzip() is None,"ZIP CRC")\n return z\ndef tags(b):\n p=0;out={}\n while p+4<=len(b):\n  k=b[p:p+4];p+=4\n  if k==b"ENDT":\n   require(p==len(b),"trailing tag data")\n   return out\n  require(k not in out and p+2<=len(b),"duplicate/truncated tag")\n  n=struct.unpack_from("<H",b,p)[0];p+=2\n  require(p+n<=len(b),"truncated tag payload")\n  out[k]=b[p:p+n];p+=n\n raise ValueError("missing ENDT")\ndef encode_tags(d):\n return b"".join(k+struct.pack("<H",len(v))+v for k,v in d.items())+b"ENDT"\ndef check_air(b):\n require(len(b)>=24 and len(b)<=2_000_000,"AIR size outside expected range")\n magic,version,off,n,cpu=struct.unpack_from("<5I",b)\n require((magic,version,off,cpu)==(0x0b17c0de,0,20,0xffffffff),"AIR wrapper header")\n require(off+n<=len(b) and n>=4 and b[off:off+4]==b"BC\\xc0\\xde","raw LLVM bitcode wrapper")\n require(len(b)%16==0 and len(b)-off-n<16 and not any(b[off+n:]),"AIR padding")\n@dataclasses.dataclass(frozen=True)\nclass Entry:\n name:str\n stage:int\n air:bytes\n mtags:dict\n pub:bytes\n priv:bytes\ndef parse_group(b, *, framing="historical"):\n require(framing in ("historical", "vendor_observed"), "unknown framing profile")\n vendor = framing == "vendor_observed"\n tail = 0 if vendor else 4\n require(len(b)>=92 and len(b)<=32_000_000 and b[:16]==MAGIC,"legacy iOS MTLB header")\n total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from("<9Q",b,16)\n require(total==len(b)==bo+bs and fo==88 and fo+4+fs+tail==po and po+ps==qo and qo+qs==bo,"MTLB section ranges")\n n=struct.unpack_from("<I",b,fo)[0];require(1<=n<=64,"entry count")\n f=fo+4; p=q=a=0; rows=[]; names=set()\n for _ in range(n):\n  require(f+4<=po-tail,"function size")\n  size=struct.unpack_from("<I",b,f)[0];require(size>=8 and f+size<=po-tail,"function bounds")\n  t=tags(b[f+4:f+size]);f+=size\n  require(tuple(t)==MTAGS,"unsupported function tag order")\n  require(t[b"NAME"].endswith(b"\\0") and b"\\0" not in t[b"NAME"][:-1],"invalid name")\n  name=t[b"NAME"][:-1].decode("ascii");require(name and name not in names,"duplicate function");names.add(name)\n  require(t[b"TYPE"] in (b"\\0",b"\\x01") and t[b"VERS"]==struct.pack("<4H",2,0,1,2),"stage/profile mismatch")\n  require(t[b"OFFT"]==struct.pack("<3Q",p,q,a) and len(t[b"MDSZ"])==8,"noncontiguous offset or size")\n  k=struct.unpack("<Q",t[b"MDSZ"])[0];require(bo+a+k<=len(b),"AIR overrun")\n  air=b[bo+a:bo+a+k];a+=k\n  check_air(air);require(t[b"HASH"]==hashlib.sha256(air).digest(),"AIR hash")\n  require(p+4<=ps and q+4<=qs,"attribute size bounds")\n  pn=struct.unpack_from("<I",b,po+p)[0];qn=struct.unpack_from("<I",b,qo+q)[0]\n  # The actual vendor-observed record length includes its own four bytes.\n  # Historical source-derived framing excludes them; retain strict readback\n  # of that profile without silently accepting either in the new writer.\n  psize=pn if vendor else pn+4\n  qsize=qn if vendor else qn+4\n  require(psize>=8 and qsize>=8 and p+psize<=ps and q+qsize<=qs,"attribute bounds")\n  pub=b[po+p+4:po+p+psize];priv=b[qo+q+4:qo+q+qsize]\n  require(not tags(priv),"unsupported private attribute tags")\n  require(set(tags(pub))<={b"VATT",b"VATY",b"CNST"},"unsupported public attribute tags")\n  p+=psize;q+=qsize\n  rows.append(Entry(name,t[b"TYPE"][0],air,t,pub,priv))\n require(f+tail==po and b[f:po]==(b"" if vendor else b"ENDT") and (p,q,a)==(ps,qs,bs),"library trailing data")\n return rows\ndef rebuild_group(rows,replacements, *, framing="historical"):\n require(framing in ("historical", "vendor_observed"), "unknown framing profile")\n vendor = framing == "vendor_observed"\n tail = b"" if vendor else b"ENDT"\n require(set(replacements)<={r.name for r in rows},"extra entry")\n f=[];pub=[];priv=[];airs=[];p=q=a=0\n for r in rows:\n  data=replacements.get(r.name,r.air);check_air(data)\n  m=dict(r.mtags);m[b"HASH"]=hashlib.sha256(data).digest();m[b"MDSZ"]=u64(len(data));m[b"OFFT"]=struct.pack("<3Q",p,q,a)\n  t=encode_tags(m);f.append(u32(len(t)+4)+t)\n  pub.append(u32(len(r.pub)+(4 if vendor else 0))+r.pub);priv.append(u32(len(r.priv)+(4 if vendor else 0))+r.priv);airs.append(data)\n  p+=4+len(r.pub);q+=4+len(r.priv);a+=len(data)\n f,pub,priv,airs=(b"".join(x) for x in (f,pub,priv,airs))\n po=88+4+len(f)+len(tail);qo=po+len(pub);bo=qo+len(priv);total=bo+len(airs)\n out=MAGIC+struct.pack("<9Q",total,88,len(f),po,len(pub),qo,len(priv),bo,len(airs))+u32(len(rows))+f+tail+pub+priv+airs\n new=parse_group(out, framing=framing)\n require([(x.name,x.stage,x.pub,x.priv) for x in new]==[(x.name,x.stage,x.pub,x.priv) for x in rows],"entry order or metadata mutated")\n require(all(x.air==replacements.get(x.name,y.air) for x,y in zip(new,rows)),"AIR readback mismatch")\n return out\ndef baseline(path,group):\n aid,digest,size,stem,count,group_sha=BASE[group]\n with read_zip(path/f"{aid}.zip",digest,size) as z:\n  m=json.loads(z.read("manifest.json"));source=z.read("generated/"+stem+".metallib")\n  require(m["engine"]==ENGINE and m["generator_git_blob"]==GEN_BLOB,"engine/generator mismatch")\n  require(sha(source)==m["payload_sha256"]==m["raw_readback_sha256"]==m["native_readback_sha256"]==group_sha,"group digest")\n  require(source==z.read("native-readback-"+stem+".metallib")==z.read("raw-readback-"+stem+".metallib"),"embedded baseline readback")\n  require(m["canonical_credit"]==0 and not m["payload_mtlb_profile"]["physical_gpu_verified"],"false baseline scope")\n  rows=parse_group(source);require(len(rows)==count and len(m["payload_entries"])==count,"group count")\n  closure=next(n for n in z.namelist() if n.startswith("producer-") and n.endswith("-closure.json"))\n  c=json.loads(z.read(closure))\n  for x,y,w in zip(rows,m["payload_entries"],c):\n   require(x.name==y["entry"]==w["entry"] and x.stage==y["mtlb_function_type"]==w["stage"],"baseline original order")\n   require(sha(x.air)==y["air_sha256"] and sha(x.air)!=y["official_air_sha256"] and len(x.air)==y["air_bytes"],"baseline actual source AIR")\n   require({k.decode():v.hex() for k,v in tags(x.pub).items()}==w["public_attribute_tags"],"baseline attributes")\n  require(rebuild_group(rows,{})==source,"byte-exact old group reconstruction")\n  p=json.loads(z.read("original-target-and-generator-proof.json"));driver=json.loads(z.read("driver-proof.json"))\n  require(p["target"]==m["target"] and p["old_target_command"]==driver["historical"] and p["full_original_generator_unmodified"],"generator/driver provenance")\n  require(blob_sha(z.read("public-source/xxd.py"))==GEN_BLOB,"actual pinned source generator")\n  return rows,m,p\ndef audit_baseline(path):\n all_rows={}\n for g in BASE:\n  rows,m,proof=baseline(path,g)\n  for x,y in zip(rows,m["payload_entries"]):\n   require(x.name not in all_rows,"cross-group duplicate")\n   all_rows[x.name]=(g,x,y)\n require(len(all_rows)==64,"not all 64 entries")\n return all_rows\nif __name__=="__main__":\n require(len(sys.argv)==2,"usage: mtlb_gate.py PINNED_BASELINE_ZIP_DIR")\n all_rows=audit_baseline(pathlib.Path(sys.argv[1]))\n print(json.dumps({"status":"baseline-read-only-exact-64","entries":len(all_rows),"groups":{g:sum(v[0]==g for v in all_rows.values()) for g in BASE},"production_replacement":False,"device_gpu_verified":False},indent=2))\n','mtlb_gate.py','exec'),framing.__dict__)

def read_tar_zst(p):
 return tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['zstd','-q','-dc',str(p)])),mode='r:')
def object_meta(b):
 native_object(b);h=struct.unpack_from('<8I',b);off=32;v=[]
 for i in range(h[4]):
  c,n=struct.unpack_from('<II',b,off);req(n>=8 and off+n<=32+h[5],'object command bounds')
  if c==0x32:v.append(struct.unpack_from('<II',b,off+8))
  off+=n
 req(v==[(2,0xf0000)],'arm64 iPhoneOS15 object only')
def norm(a):return sha(json.dumps([x.replace('/home/runner/work/_temp/engine-3479-pure-linux','<WORK>') for x in a],separators=(',',':')).encode())
def proof_features(image):
 b=image.read_bytes();h=struct.unpack_from('<8I',b);off=32;sects=[];st=None
 for _ in range(h[4]):
  c,n=struct.unpack_from('<II',b,off)
  if c==0x19:
   for j in range(struct.unpack_from('<I',b,off+64)[0]):
    p=off+72+j*80;name=b[p:p+16].rstrip(bytes([0])).decode();seg=b[p+16:p+32].rstrip(bytes([0])).decode()
    va,sz,fo=struct.unpack_from('<QQI',b,p+32);sects.append((seg,name,va,sz,fo))
  if c==2:st=struct.unpack_from('<4I',b,off+8)
  off+=n
 req(st is not None,'actual linked symtab')
 so,ns,ss,sl=st;syms={}
 for i in range(ns):
  x,t,s,d,v=struct.unpack_from('<IBBHQ',b,so+i*16)
  if x and not t&0xe0 and t&0xe==0xe:
   name=b[ss+x:b.index(bytes([0]),ss+x,ss+sl)].decode(errors='replace');syms[name]=v
 name='__ZN4dart4Dart14FeaturesStringEPNS_12IsolateGroupENS_8Snapshot4KindE'
 add='__ZN4dart14BaseTextBuffer9AddStringEPKc'
 req(name in syms and add in syms,'actual linked Dart feature/AddString function symbol')
 start=syms[name];at=syms[add]
 def filepos(va):
  for seg,n,a,s,f in sects:
   if a<=va<a+s and f:return f+va-a
  return None
 def cstring(va):
  if va is None:return None
  p=filepos(va)
  if p is None:return None
  d=b[p:p+256].split(bytes([0]),1)[0]
  if d and len(d)<120 and all(32<=x<127 for x in d):return d.decode()
 def signed(v,w):return v-(1<<w) if v&(1<<(w-1)) else v
 end=min([v for v in syms.values() if v>start and v<start+8192] or [start+8192]);regs={};calls=[]
 for pc in range(start,end,4):
  p=filepos(pc)
  if p is None:break
  w=struct.unpack_from('<I',b,p)[0]
  if w&0x9f000000==0x90000000:
   r=w&31;imm=signed(((w>>5)&0x7ffff)<<2|((w>>29)&3),21)
   regs[r]=(pc&~0xfff)+(imm<<12)
  elif w&0x9f000000==0x10000000:
   r=w&31;regs[r]=pc+signed(((w>>5)&0x7ffff)<<2|((w>>29)&3),21)
  elif w&0xff000000==0x91000000:
   rd=w&31;rn=(w>>5)&31;v=regs.get(rn)
   if v is not None:regs[rd]=v+(((w>>10)&0xfff)<<(12 if w&(1<<22) else 0))
   else:regs.pop(rd,None)
  elif w&0xfc000000==0x94000000:
   ca=pc+(signed(w&0x3ffffff,26)<<2)
   if ca==at:calls.append({'actual_instruction_va':hex(pc),'instruction':hex(w),'call_target':hex(ca),'argument_x1_va':hex(regs[1]) if 1 in regs else None,'literal':cstring(regs.get(1))})
   # Caller-clobbered registers cannot be inferred across calls.
   for r in range(19):regs.pop(r,None)
 # Known old actual AOT snapshot feature header expected from retained App.
 expected='product no-asan no-msan no-tsan no-shared_data no-code_comments no-dwarf_stack_traces arm64 ios no-compressed-pointers'
 first=calls[0] if calls else None
 col4=[n for n in syms if 'CidIndexedTableIiJNS_8ClassPtrEjNS_18UnboxedFieldBitmapEEE' in n]
 col6=[n for n in syms if 'CidIndexedTableIiJNS_8ClassPtrEjNS_18UnboxedFieldBitmapEhPKcEE' in n]
 v={'actual_function':name,'actual_function_va':hex(start),'actual_AddString_method_va':hex(at),'actual_direct_calls':calls,'first_AddString_literal':first,'snapshot_version_present':b'0451907c2eaa8467e848c0067bfe8ed4' in b,'expected_app_snapshot_features':expected,'all_expected_tokens_present_as_literal_bytes':all(x.encode() in b for x in expected.split()),'actual_four_column_symbols':col4,'actual_six_column_symbols':col6,'actual_full_runtime_features_executed':False,'physical_runtime_verified':False}
 report('actual-linked-Dart-PRODUCT-features.json',v)
 req(first and first['literal']=='product' and v['snapshot_version_present'] and col4 and not col6,'actual linked product features or ClassTable ABI gate')
 return v
def main():
 req(shutil.disk_usage(root).free>7_000_000_000,'adequate disk for native coherent link')
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as e:files=dict(e.map(fetch,source_specs))
 tools=pinned_tools(files['host-llvm23.zip'])
 artroot=pathlib.Path(os.environ['RUNNER_TEMP'])/'product-link-artifacts'
 graph=zipfile.ZipFile(artroot/'18446345175.zip');req(graph.testzip() is None,'corrected graph ZIP')
 d={r['target']:r for r in json.loads(graph.read('target-delta.json'))}
 g=json.loads(graph.read('product-graph-delta.json'));req(g['product']['unique_link_object_members']==3031 and g['product_profile']['dart_runtime_product']==282,'corrected actual graph')
 crows=json.loads(graph.read('product/ordered-link-object-census.json'));census=[r['target'] for r in crows];req(len(census)==3031 and len(set(census))==3031,'unique corrected graph slots')
 rsp=graph.read('product/libFlutter.dylib.rsp.exact-in_newline');req(sha(rsp)=='485333d6c92dab20f86cacdba9265aaecf1ce907b184324356415424385173e1','corrected exact response file')
 prod_arch=json.loads(graph.read('product/original-link-archives.json'));req(len(prod_arch)==6,'corrected archives')
 audit=zipfile.ZipFile(artroot/'18447641321.zip');req(audit.testzip() is None,'audit ZIP')
 auditrows=json.loads(audit.read('unchanged-native-candidates.json'));swift=json.loads(audit.read('swift-bridge-reuse-receipt.json'))
 req(auditrows['count']==2394 and len(auditrows['extra_dart_reference_review'])==2 and len(swift['actual_bridge_header_closure'])==24 and not swift['PRODUCT_conditional_hits'],'measured conservative proof')
 extra={r['target'] for r in auditrows['extra_dart_reference_review']};req(extra=={'obj/flutter/fml/fml.trace_event.o','obj/flutter/shell/profiling/profiling.sampling_profiler.o'},'measured exact extra two')
 unchanged={r['target']:r for r in auditrows['candidates'] if r['target'] not in extra};req(len(unchanged)==2392,'remaining old graph unaffected candidates')
 swiftrows=swift['same_native_source_ports'];req(len(swiftrows)==9 and not any(x['dart_symbol_hits'] or x['dart_debug_path_hits'] for x in swiftrows.values()),'actual Swift imported public interfaces only')
 oldz=zipfile.ZipFile(files['native-overlays.zip']);req(oldz.testzip() is None,'old overlay ZIP')
 ad=json.loads(oldz.read('receipts/actual-native-admission.json'));prior={r['target']:r for r in ad['ordered_native_receipts']};req(len(prior)==3070 and ad['native_payload_admission_verified'],'exact final old selected map')
 oldorig=oldz.read('receipts/original.rsp').decode().splitlines();oldprod=oldz.read('receipts/production-without-compute-test.rsp').decode().splitlines()
 omit=[n for n in oldorig if n not in oldprod];req(len(omit)==1 and 'compute' in omit[0] and omit[0] in census,'exact test-only compute')
 test=omit[0];prod=[n for n in rsp.decode().splitlines() if n!=test];req(len(prod)==2958 and len(rsp.decode().splitlines())==2959,'corrected production exact RSP minus compute')
 flat=[]
 for t in prod:flat.extend(prod_arch[t]['ordered_members'] if t in prod_arch else [t])
 req(len(flat)==3030 and len(set(flat))==3030 and set(flat)==set(census)-{test},'actual corrected expanded link order/slots')
 rp=out/'product-production.rsp';rp.write_text('\n'.join(prod)+'\n')
 report('exact-link-response-receipt.json',{'product_original_rsp_sha256':sha(rsp),'production_sha256':sha(rp.read_bytes()),'production_inputs':len(prod),'expanded_slots':len(flat),'test_only_compute_omitted':test,'expanded_order_sha256':sha(dump(flat))})
 aar=json.loads(oldz.read('receipts/archive-receipt.json'));archives=aar['archives'];archive_map={x['path']:x for x in archives}
 dartarchive='obj/flutter/third_party/dart/runtime/libdart_aotruntime.a'
 req(set(archive_map)==set(prod_arch),'exact six archive paths retained')
 retained_arch=[x for x in archives if x['path']!=dartarchive]
 for x in retained_arch:req([m['target'] for m in x['members']]==prod_arch[x['path']]['ordered_members'],'five unchanged archive orders')
 prov=check(oldz.read('receipts/projected-provider-evidence.json'),2548108,'6d4a52b3fe01962edbe3f5522042455e1611266618a897379b52702a6f60fefb');pd=json.loads(prov)
 req(pd['provider_proof_not_Apple_SDK_or_current_runtime'],'factual projection label')
 groups={};ifaces=[];idir=root/'interfaces';idir.mkdir()
 def ver(v):return '.'.join(map(str,(v>>16,(v>>8)&255,v&255)))
 for r in sorted(pd['providers'],key=lambda x:x['ordinal']):
  ordinal,install,current,compat,cmd=[r[k] for k in ('ordinal','install_name','current','compatibility','load_command')];symbols=r['symbols']
  body='--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: '+json.dumps(install)+'\ncurrent-version: '+ver(current)+'\ncompatibility-version: '+ver(compat)+'\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ '+', '.join(json.dumps(x) for x in sorted(symbols))+' ]\n...\n'
  req(sha(body.encode())==r['interface_sha256'],'actual factual prior interface unchanged')
  file=idir/f'observed-{ordinal:02d}.tbd';file.write_text(body)
  if cmd=='0x80000018':ifaces.append('-weak_library')
  ifaces.append(str(file.resolve()));groups[(ordinal,install,current,compat,cmd)]=symbols
 report('provider-projection-receipt.json',{'source_sha256':sha(prov),'providers':len(groups),'no_SDK_or_system_bodies':True,'prior_actual_symbols_only':True})
 native=root/'native';native.mkdir();support=[];chosen={};fresh={}
 retain=(set(unchanged)|set(swiftrows))-{test}
 def add(t,b,r,origin):
  req(t not in retain and t in flat and t not in fresh and t not in chosen,'fresh target duplicate or unexpected: '+t)
  check(b,r['native_bytes'],r['native_sha256']);object_meta(b)
  store_member(native,t,b,r['native_bytes'],r['native_sha256'])
  fresh[t]={'target':t,'native_sha256':r['native_sha256'],'native_bytes':r['native_bytes'],'origin':origin,'fresh_or_exact_source_port':True};chosen[t]=fresh[t]
 sr=json.loads(files['snapshot-receipt.json'].read_bytes());req(sr['member_count']==3085,'old snapshot exact')
 def restore(m,r,t):
  b=t.extractfile(m).read();check(b,r['bytes'],r['sha256']);kind=r['kind']
  if kind=='native-slot':
   target=r['path'].removeprefix('stage/');req(target in prior,'old slot')
   if target in retain:
    if 'native/'+target in oldz.namelist():b=oldz.read('native/'+target)
    p=prior[target];a=unchanged.get(target) or swiftrows.get(target)
    check(b,p['native_bytes'],p['native_sha256']);req(a['sha256']==p['native_sha256'],'actual conservative audit identity')
    object_meta(b);store_member(native,target,b,p['native_bytes'],p['native_sha256']);chosen[target]={'target':target,'native_sha256':p['native_sha256'],'native_bytes':p['native_bytes'],'origin':'verified old unchanged graph or Swift bridge','fresh_or_exact_source_port':False}
  elif kind=='original-archive':
   target=r['path'].removeprefix('stage/')
   if target!=dartarchive:store_member(native,target,b,r['bytes'],r['sha256'])
  elif kind=='explicit-support':
   native_object(b);support.append(store_member(native,r['path'],b,r['bytes'],r['sha256']))
  else:req(kind=='admission-proof','unexpected snapshot kind')
  return True
 stream_tar(files['native-stage.tar.zst'],sr['members'],sr['inner_tar_bytes'],sr['inner_tar_sha256'],restore)
 req(set(chosen)==retain and len(support)==4,'exact unchanged production slots/actual support')
 req([x.name for x in support]==[r['identity'].split('::support:',1)[1] for r in ad['alternate_support_receipt']],'support order')
 for x,r in zip(support,ad['alternate_support_receipt']):req(hfile(x)==(r['sha256'],r['bytes']),'support actual old strict bytes')
 union=json.loads(files['product-aot-union-receipt.json'].read_bytes());req(union['all_282']==282,'published corrected Dart AOT stage')
 aot_receipts=read_tar_zst(files['product-dart-aot-receipts.tar.zst'])
 for i in range(4):
  rows=json.load(aot_receipts.extractfile(f'lane-{i}/product-aot-object-receipts.json'))
  req(len(rows)==70,'actual 70 target shard')
  with read_tar_zst(files[f'product-dart-aot-lane-{i}.tar.zst']) as tf:
   for r in rows:
    t=r['target'];req(r['status']=='verified-product-object' and '-DPRODUCT' in r['actual_argv'] and d[t]['new_command_sha256']==r['normalized_argv_sha256'],'corrected PRODUCT AOT gate')
    add(t,tf.extractfile('native/'+t).read(),r,'published PRODUCT AOT shard '+str(i))
 with read_tar_zst(files['product-dart-aot-controls.tar.zst']) as tf:
  rows=json.load(tf.extractfile('controls/product-object-receipts.json'));req(len(rows)==2,'two controls')
  for r in rows:
   t=r['target'];n=t.rsplit('.',2)[1];req('-DPRODUCT' in r['exact_argv'] and norm(r['exact_argv'])==d[t]['new_command_sha256'],'actual PRODUCT control exact argv')
   add(t,tf.extractfile('controls/'+n+'.product.native.o').read(),r,'published PRODUCT controls')
 req(len(fresh)==282,'complete published PRODUCT AOT')
 for aid,kind in [[18446720626,"nonvm"],[18446277632,"nonvm"],[18445927267,"nonvm"],[18446761845,"nonvm"],[18446197020,"nonvm"],[18446103739,"nonvm"],[18447100818,"affected"],[18446718282,"affected"],[18446607339,"affected"],[18445944008,"affected"],[18447003287,"affected"],[18447296419,"affected"],[18447156879,"affected"],[18446764430,"affected"],[18446997304,"affected"],[18446009703,"affected"]]:
  with zipfile.ZipFile(artroot/(str(aid)+'.zip')) as z:
   req(z.testzip() is None,'actual affected object ZIP CRC')
   if aid==18446764430:
    q=json.loads(z.read('product-geometry-graph-identity.json'));req(q['actual_develop_product_driver_identity'],'actual corrected graph identity')
    rows=json.loads(z.read('shell-corrected-provenance.json'));req(len(rows)==5,'five measured geometry')
    for r in rows:
     t=r['target'];req(r['status']=='verified-old-geometry-availability-replacement' and norm(r['historical_driver'])==d[t]['new_command_sha256'],'actual geometry profile corrected command')
     add(t,z.read(r['native_path']),r,'geometry actual corrected repro '+str(aid))
    continue
   f='product-'+kind+'-object-receipts.json';rows=json.loads(z.read(f));rows=[r for r in rows if r['status']=='verified-product-object']
   summary=json.loads(z.read('product-'+kind+'-lane-summary.json'));pk=z.read('verified-product-aot.tar.zst');check(pk,summary['packed']['packed_bytes'],summary['packed']['packed_sha256'])
   tb=subprocess.check_output(['zstd','-q','-dc'],input=pk);check(tb,summary['packed']['tar_bytes'],summary['packed']['tar_sha256'])
   with tarfile.open(fileobj=io.BytesIO(tb),mode='r:') as tf:
    for r in rows:
     t=r['target'];req(r['normalized_argv_sha256']==d[t]['new_command_sha256'],'actual corrected affected command')
     add(t,tf.extractfile('native/'+t).read(),r,kind+' actual source object '+str(aid))
 req(len(fresh)==282+116+227+2,'complete corrected AOT/non-AOT/affected/hidden source closures')
 with zipfile.ZipFile(artroot/'18445670664.zip') as z:
  req(z.testzip() is None,'shader correction ZIP CRC')
  rows=json.loads(z.read('exact-three-source-data-slot-replacement.json'))
  expected={'entity':'9f7653dfc9338dc2cf69a74e10eb85267b62a16842d8d8cbfef16be58fdb7864','modern':'e4acde95d17a200f6e9ba29be763e35cde6ac3907d454b3e99b5b7695bbe06e7','framebuffer_blend':'9863bdf7da4ac265f699ada9e9fad875fc0dc5bed9460177585fa69b8f28e48b'}
  req(len(rows)==3,'exact three source-data corrected')
  for t,r in rows.items():
   stem=next(s for s in expected if t.endswith('.'+s+'_shaders.o'));b=z.read('framing-corrected-data/'+stem+'.o');req(sha(b)==expected[stem]==r['new_native_sha256'] and r['actual_metadata_TLV_and_AIR_unchanged'],'actual corrected source shader data only')
   add(t,b,{'native_sha256':sha(b),'native_bytes':len(b)},'corrected shader source artifact18445670664')
 req(len(chosen)==3030 and set(chosen)==set(flat) and len(fresh)==630,'complete actual corrected production map')
 # Exact three real C linkage repairs measured by the failed strict native
 # link. No other object may differ from the actual prior coherent stage.
 before=zipfile.ZipFile(artroot/'18447344117.zip');req(before.testzip() is None,'exact prior actual link failure receipt')
 prev=json.loads(before.read('physical-selected-product-receipts.json'));old={r['target']:r for r in prev['actual_selected']}
 req(prev['actual_production_order']==flat and set(old)==set(chosen),'prior actual coherent order')
 req(all(chosen[t]['native_sha256']==old[t]['native_sha256'] for t in flat),'no unrelated change before three-slot repair')
 corrected={}
 for aid in [18447588329,18447527577,18447128225]:
  with zipfile.ZipFile(artroot/(str(aid)+'.zip')) as z:
   req(z.testzip() is None,'exact C linkage repair zip')
   rows=json.loads(z.read('product-affected-object-receipts.json'));req(len(rows)==1 and rows[0]['status']=='verified-product-object','one exact target repair')
   r=rows[0];t=r['target'];delta=r['actual_cabi_only_symbol_delta']
   req(delta['prior_native_sha256']==chosen[t]['native_sha256'] and delta['defined_surface_unchanged'] and delta['all_other_undefined_symbols_and_weak_flags_unchanged'],'actual single C linkage delta')
   req(r['normalized_argv_sha256']==d[t]['new_command_sha256'] and t in fresh and t not in corrected,'exact corrected original graph command')
   sm=json.loads(z.read('product-affected-lane-summary.json'));pk=z.read('verified-product-aot.tar.zst');check(pk,sm['packed']['packed_bytes'],sm['packed']['packed_sha256'])
   tb=subprocess.check_output(['zstd','-q','-dc'],input=pk);check(tb,sm['packed']['tar_bytes'],sm['packed']['tar_sha256'])
   with tarfile.open(fileobj=io.BytesIO(tb),mode='r:') as tf:b=tf.extractfile('native/'+t).read()
   check(b,r['native_bytes'],r['native_sha256']);object_meta(b)
   req(hfile(native/t)==(chosen[t]['native_sha256'],chosen[t]['native_bytes']),'old actual measured wrong-linkage object at exact target')
   (native/t).write_bytes(b)
   chosen[t]={'target':t,'native_sha256':r['native_sha256'],'native_bytes':r['native_bytes'],'origin':'exact public C linkage repair '+str(aid),'fresh_or_exact_source_port':True}
   fresh[t]=chosen[t];corrected[t]={'actual_delta':delta,'new':chosen[t],'original':old[t]}
 req(len(corrected)==3 and {t for t in chosen if chosen[t]['native_sha256']!=old[t]['native_sha256']}==set(corrected),'only three actual corrected bytes differ')
 report('exact-three-cabi-replacements.json',corrected)
 report('physical-selected-product-receipts.json',{'actual_production_order':flat,'actual_selected':[chosen[t] for t in flat],'fresh_objects':len(fresh),'retained_old_graph_invariant_and_swift':len(retain),'no_old_nonPRODUCT_VM_objects_retained':True,'old_stage_members_verified':sr['member_count'],'test_only_compute_omitted':test})
 # Reconstruct only corrected Dart archive in actual GN member order; verify
 # five unchanged archives against old exact selected member receipts.
 report('unchanged-five-archives.json',verify_archives(native,tools['llvm-ar'],retained_arch))
 order=prod_arch[dartarchive]['ordered_members'];req(len(order)==4 and [r['target'] for r in union['archive_members_ordered']]==order,'exact corrected Dart archive member order')
 dest=native/dartarchive;dest.parent.mkdir(parents=True,exist_ok=True);req(not dest.exists(),'old non-PRODUCT archive must never be restored')
 subprocess.run([tools['llvm-ar'],'rcs',str(dest)]+[str(native/t) for t in order],check=True)
 listing=subprocess.check_output([tools['llvm-ar'],'t',str(dest)],text=True).splitlines();req(listing==[pathlib.Path(t).name for t in order],'actual Dart archive order')
 for t,n in zip(order,listing):
  b=subprocess.check_output([tools['llvm-ar'],'p',str(dest),n]);req(sha(b)==chosen[t]['native_sha256'],'actual Dart archive member readback')
 req(hfile(dest)==hfile(files['libdart_aotruntime.native.a']),'actual corrected archive byte identity with verified stage')
 report('corrected-archive-receipt.json',{'path':dartarchive,'actual_sha256':hfile(dest)[0],'actual_bytes':hfile(dest)[1],'actual_members':[chosen[t] for t in order],'actual_listing':listing,'other_five_unchanged':True})
 deps=root/'deps';deps.mkdir()
 with zipfile.ZipFile(files['dependency-libs.zip']) as z:
  req(z.testzip() is None,'actual supplemental dependency zip')
  crt=store_member(deps,'old-compiler-rt-availability.o',z.read('lib/os_version_check.ios-arm64.o'),4552,'ed7de6759a6870c357e7717a135609d9ac5da3962a47de7c9f3d57f232e4e72d')
  sw=store_member(deps,'libswiftCompatibility56-candidate.a',z.read('lib/libswiftCompatibility56-candidate.a'),45520,'6cf8f66ae2b611d5a08d4bfd5efdff7b2d30e505cdd0e2437dcd1e9956901b8e')
  native_object(crt.read_bytes());req(len(subprocess.check_output([tools['llvm-ar'],'t',str(sw)],text=True).splitlines())==15,'actual Swift56 support')
 raw=subprocess.check_output(['curl','-fLsS','--max-time','120','https://llvm.googlesource.com/llvm-project/libcxxabi/+/a4dda1589d37a7e4b4f7a81ebad01b1083f2e726/lib/new-delete.exp?format=TEXT'])
 exp=root/'new-delete.exp';exp.write_bytes(check(base64.b64decode(b''.join(raw.split()),validate=True),479,'c91e6574491b8b45f003e85a18f201b4ad3df976b4294fd609295a5df67b1a11'))
 label='coherent-product-native';image=out/(label+'.dylib')
 argv=[tools['ld64.lld'],'--error-limit=0','-dylib','-arch','arm64','-platform_version','ios','15.0','15.0','-install_name','@rpath/Flutter.framework/Flutter','-application_extension','-dead_strip','-unexported_symbols_list',str(exp),'-undefined','error','-filelist',str(rp),'-why_load','-map',str(out/(label+'.map')),'-o',str(image)]+[str(x) for x in support]+[str(crt),str(sw)]+ifaces
 report('actual-native-link-argv.json',argv);metrics=run_link(label,native,argv)
 req(metrics['exit_code']==0 and not metrics['controlled_limit'] and not metrics['actual_unique_undefined'] and not metrics['actual_other_error_lines'] and image.exists(),'strict coherent PRODUCT link failure, preserve logs')
 # Actual linked shader bytes and physical length symbols from corrected data.
 inspector.PRODUCTION_PAYLOADS={'_impeller_entity_shaders_data':(231335,'ab4d8fa97488ef20eefa9e5b3a72e78aef5bd3c6062ce5f8c6b0b83b0eaf1566'),'_impeller_modern_shaders_data':(20101,'aa8b69b00676f61deade6e82d4c5ab710551e7cacc8f2b8d7db737753bc36d22'),'_impeller_framebuffer_blend_shaders_data':(10992,'262a6a329a15ee95c29dedf0f8426db8fce4d4b9ce09f88570674a11e9fd3381')}
 reqsym=set(json.loads(files['source-input-manifest.json'].read_bytes())['required_public_export_symbols']);req(len(reqsym)==57,'old public ABI 57')
 with zipfile.ZipFile(files['strict-linux-facts.zip']) as z:baseline=json.loads(z.read('production-without-compute-test.candidate-macho-metadata.json'))
 mc=inspect_output(image,label,groups,reqsym,baseline)
 req(not mc['required_public_exports_missing'] and mc['native_candidate_structural_core_ok'] and mc['production_shader_exact_named_bytes_and_lengths'],'actual coherent linked public shader/metadata gate')
 report('coherent-product-section-facts.json',section_facts(image))
 # Preserve independent actual disassembly evidence even if a later static gate fails.
 q=subprocess.run([tools['llvm-objdump'],'--disassemble-symbols=__ZN4dart4Dart14FeaturesStringEPNS_12IsolateGroupENS_8Snapshot4KindE',str(image)],capture_output=True,text=True,timeout=60)
 (out/'actual-linked-features-objdump.txt').write_text(q.stdout+q.stderr)
 feats=proof_features(image)
 # No old framework binary used; only immutable old source-profile resources.
 with tarfile.open(files['framework.tar.gz'],'r:gz') as tf:
  members={}
  for m in tf:
   safe(m.name);req(m.isfile() and m.name not in members,'old package safe path')
   members[m.name]=(tf.extractfile(m).read(),m.mode)
 manifest=json.loads(members['diagnostic-package-manifest.json'][0]);req(manifest['engine_revision']=='89c39edfdfae2949f6806e4a315c0c08522238b7','exact old framework version')
 req(set(members)==set(manifest['files'])|{'diagnostic-package-manifest.json'},'actual exact old package file set')
 for n,v in manifest['files'].items():
  b,mode=members[n];check(b,v['bytes'],v['sha256']);req(oct(mode)==v['mode'],'old resource mode')
 members['Flutter.framework/Flutter']=(image.read_bytes(),0o755)
 members['README-DIAGNOSTIC.txt']=(b'Experimental coherent Flutter 3.47.9 release-mode PRODUCT source profile, produced on Linux, corrected Metal framing. Strict static link and actual first product feature literal checked; no Apple SDK/runtime/GPU or physical device validation claim.\n',0o644)
 manifest.update({'source_profile':'corrected old PRODUCT coherent source-profile','corrected_Dart_PRODUCT':True,'source_metal_framing':'vendor_observed','device_runtime_verified':False,'apple_sdk_used':False,'physical_runtime_verified':False})
 manifest['files']={n:{'bytes':len(b),'sha256':sha(b),'mode':oct(mode)} for n,(b,mode) in members.items() if n!='diagnostic-package-manifest.json'}
 members['diagnostic-package-manifest.json']=(dump(manifest),0o644)
 package=out/'flutter-3.47.9-ios-arm64-coherent-product-framework-diagnostic.tar.gz'
 with package.open('wb') as stored,gzip.GzipFile(filename='',mode='wb',fileobj=stored,mtime=0) as zz,tarfile.open(fileobj=zz,mode='w') as tf:
  for n,(b,mode) in members.items():
   ti=tarfile.TarInfo(n);ti.size=len(b);ti.mode=mode;ti.mtime=0;tf.addfile(ti,io.BytesIO(b))
 with tarfile.open(package,'r:gz') as tf:req({m.name:(tf.extractfile(m).read(),m.mode) for m in tf}==members,'actual final package readback')
 result={'candidate_sha256':mc['native_sha256'],'candidate_bytes':mc['native_bytes'],'fresh_verified_objects':len(fresh),'production_slots':3030,'old_graph_invariant_or_Swift_source_ports':len(retain),'actual_strict_link_exit':0,'actual_required_public_exports_verified':57,'actual_exports':len(mc['actual_export_trie_symbols']),'actual_dynamic_imports':len(mc['actual_dynamic_imports']),'actual_first_Dart_feature':feats['first_AddString_literal']['literal'],'actual_snapshot_version_verified':feats['snapshot_version_present'],'actual_four_column_ClassTable_symbols':len(feats['actual_four_column_symbols']),'actual_six_column_ClassTable_symbols':len(feats['actual_six_column_symbols']),'actual_full_runtime_features_executed':False,'actual_corrected_shader_data_verified':True,'physical_runtime_verified':False,'APPLE_SDK_used':False,'framework_archive_sha256':hfile(package)[0],'framework_archive_bytes':hfile(package)[1],'published_release_modified':False}
 report('result.json',result);print('ACTUAL_COHERENT_PRODUCT_LINK',json.dumps(result),flush=True)
try:main()
except BaseException as e:
 report('failure.json',{'error':str(e),'type':type(e).__name__,'traceback':traceback.format_exc(),'no_fabricated_provider':True,'physical_runtime_verified':False});raise
