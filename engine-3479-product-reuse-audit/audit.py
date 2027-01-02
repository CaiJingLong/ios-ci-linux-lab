import pathlib,sys,hashlib,json,zipfile,tarfile,subprocess,struct,re,shlex,collections
P=pathlib.Path;work,out,src=map(P,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
def save(name,a):(out/name).write_text(json.dumps(a,indent=2,sort_keys=True)+'\n')
graph=zipfile.ZipFile(work/'product-graph.zip');assert graph.testzip() is None
delta={r['target']:r for r in json.loads(graph.read('target-delta.json'))}
O=json.loads(graph.read('develop/all-transitive-original-edges.json'));N=json.loads(graph.read('product/all-transitive-original-edges.json'))
cmds={}
for l in graph.read('product/ninja-commands.txt').decode().splitlines():
 try:a=shlex.split(l)
 except ValueError:continue
 if '-o' in a and a[a.index('-o')+1] in delta:cmds[a[a.index('-o')+1]]=a
changed={t for t,r in delta.items() if r['status']=='command-changed'}
removed={t for t,r in delta.items() if r['status']=='removed'}
affected={t for t,r in delta.items() if r['status']=='graph-dirty' or (r['status'] not in ('removed','command-changed') and any(x.startswith('-I') and 'third_party/dart/runtime' in x for x in cmds.get(t,[])))}
assert len(changed)==399 and len(removed)==39 and len(affected)==233
swift=sorted(t for t in affected if '/InternalFlutterSwift/' in t and t not in cmds);assert len(swift)==7
shader={t for t in delta if '/embed_mtl_' in t and 'compute' not in t};assert len(shader)==3
no_direct={t for t,r in delta.items() if r['status']=='no-direct-command-parsed-no-reuse-credit'}
remain=set(delta)-changed-removed-affected-shader-no_direct
assert len(remain)==2394,len(remain)
# Never treat these historical native slots as new PRODUCT compilation.
def symbols(b):
 h=struct.unpack_from('<8I',b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==1
 pos=32;st=None;plat=[]
 for _ in range(h[4]):
  c,n=struct.unpack_from('<II',b,pos);assert n>=8 and pos+n<=32+h[5]
  if c==2:st=struct.unpack_from('<4I',b,pos+8)
  if c==0x32:plat.append(struct.unpack_from('<III',b,pos+8))
  pos+=n
 assert len(plat)==1 and plat[0][:2]==(2,0xf0000)
 if not st:return [],[]
 off,n,ss,sz=st;defs=[];undef=[]
 for i in range(n):
  ix,ty,sect,desc,val=struct.unpack_from('<IBBHQ',b,off+16*i)
  if ty&0xe0 or not ty&1:continue
  name=b[ss+ix:b.index(b'\x00',ss+ix,ss+sz)].decode(errors='replace')
  if ty&0x0e==0 and val==0:undef.append(name)
  else:defs.append(name)
 return sorted(defs),sorted(undef)
pro=json.loads((work/'PROVENANCE.json').read_text())
a=next(x for x in pro['release_assets'] if x['name']=='old3479-verified-stage.tar.zst')
members={r['path']:r for r in a['members']}
overlay=zipfile.ZipFile(work/'final-native-overlays-and-link-receipts.zip');assert overlay.testzip() is None
selected={r['target']:r for r in json.loads(overlay.read('receipts/actual-native-admission.json'))['ordered_native_receipts']};assert len(selected)==3070
ov=next(x for x in pro['release_assets'] if x['name']=='final-native-overlays-and-link-receipts.zip')
for r in ov['members']:
 b=overlay.read(r['member']);assert len(b)==r['bytes'] and sha(b)==r['sha256']
oldslots={};scan={};swiftrows={}
def audit(t,b):
 r=selected[t];assert len(b)==r['native_bytes'] and sha(b)==r['native_sha256']
 D,U=symbols(b)
 hits=sorted(x for x in D+U if re.search(r'(^_Dart|4dart|dart::|DART_PRECOMPILED_RUNTIME)',x))
 paths=[x.decode() for x in [b'third_party/dart/runtime',b'dart_api.h',b'dart_native_api.h',b'dart_api_dl.h'] if x in b]
 row={'target':t,'sha256':r['native_sha256'],'bytes':len(b),'profile':r['profile'],'dart_symbol_hits':hits,'dart_debug_path_hits':paths}
 if t in swift or t in no_direct:
  row['actual_native_exports']=D;row['actual_native_imports']=U;swiftrows[t]=row
 else:scan[t]=row
# Stream verified baseline archive; inspect final overlay separately rather
# than silently substituting pre-overlay baseline data.
p=subprocess.Popen(['zstd','-dc',str(work/'old3479-verified-stage.tar.zst')],stdout=subprocess.PIPE)
with tarfile.open(fileobj=p.stdout,mode='r|') as f:
 seen=set()
 for ent in f:
  if not ent.isfile():continue
  name=ent.name
  if name not in members:continue
  b=f.extractfile(ent).read();m=members[name];assert len(b)==m['bytes'] and sha(b)==m['sha256'];seen.add(name)
  if name.startswith('stage/') and name[6:] in remain|set(swift)|no_direct:
   t=name[6:]
   if 'native/'+t in overlay.namelist():b=overlay.read('native/'+t)
   audit(t,b)
assert p.wait()==0 and seen==set(members),(len(seen),len(members))
assert set(scan)==remain and set(swiftrows)==set(swift)|no_direct
hits=[r for r in scan.values() if r['dart_symbol_hits'] or r['dart_debug_path_hits']]
save('unchanged-native-candidates.json',{'count':len(scan),'scope':'graph-unchanged, no direct Dart include flag, no native recompilation credit; actual Dart symbol/debug scan (not complete preprocessor proof)','candidates':sorted(scan.values(),key=lambda x:x['target']),'extra_dart_reference_review':hits,'excluded_changed':sorted(changed),'excluded_removed':sorted(removed),'excluded_affected':sorted(affected),'excluded_shader_correction':sorted(shader),'excluded_no_direct':sorted(no_direct)})
save('swift-native-object-scan.json',swiftrows)
# All nine Swift original rule identity verified; graph dirty is order-only.
oldlines=[l for l in graph.read('develop/ninja-commands.txt').decode().splitlines() if 'swiftc.py --module-name InternalFlutterSwift' in l]
newlines=[l for l in graph.read('product/ninja-commands.txt').decode().splitlines() if 'swiftc.py --module-name InternalFlutterSwift' in l]
assert oldlines==newlines and len(oldlines)==2
for t in swift:
 assert O[t]==N[t] and len(N[t]['inputs']['explicit'])==7 and len(N[t]['inputs']['order_only'])==2 and not N[t]['inputs']['implicit']
 # All explicit Swift inputs are source files with no generated target edge.
 assert not any(x in N for x in N[t]['inputs']['explicit'])
def check_source(rel):
 p=src/rel;assert p.is_file(),rel;b=p.read_bytes()
 q=subprocess.check_output(['git','-C',str(src.parent.parent),'rev-parse','HEAD:engine/src/'+str(rel)],text=True).strip()
 blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest();assert q==blob
 return {'path':str(rel),'git_blob_sha':blob,'sha256':sha(b),'bytes':len(b)}
root=src/'flutter/shell/platform/darwin'
bridge=['flutter/shell/platform/darwin/ios/InternalFlutterSwift-Bridging-Header.h','flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon-Bridging-Header.h']
includes=[root/'ios/framework/Headers',root/'common/framework/Headers',root/'ios/framework',src]
q=[src/x for x in bridge];seen=set();headers=[];external=set();macro_hits=[]
while q:
 f=q.pop()
 if f in seen:continue
 seen.add(f);b=f.read_text();r=check_source(f.relative_to(src));headers.append(r)
 # Mode-specific local conditional would preclude this proof.
 for l in b.splitlines():
  if re.search(r'^\s*#\s*(if|ifdef|ifndef|elif)\b.*\b(PRODUCT|DART_PRECOMPILED_RUNTIME|SUPPORT_PERFETTO|DART_RUNTIME_MODE)\b',l):macro_hits.append((str(f.relative_to(src)),l))
 for typ,inc in re.findall(r'^\s*#\s*(?:include|import)\s*(["<])([^">]+)[">]',b,re.M):
  pools=[f.parent,*includes]
  hit=[d/inc for d in pools if (d/inc).is_file()]
  if hit:
   h=hit[0].resolve();assert h.is_relative_to(root),h;q.append(h)
  else:
   assert typ=='<' and not inc.startswith(('Flutter/','flutter/','dart/')),inc;external.add(inc)
assert not macro_hits
sourcepaths=[]
for t in swift:
 name=t.rsplit('/',1)[-1][:-2]+'.swift';sourcepaths.append(check_source(P('flutter/shell/platform/darwin/ios/framework/Source')/name))
for name in ['Logger.swift','Tracing+TraceScope.swift']:sourcepaths.append(check_source(P('flutter/shell/platform/darwin/common/framework/Source')/name))
assert len(sourcepaths)==9
assert not any(r['dart_symbol_hits'] or r['dart_debug_path_hits'] for r in swiftrows.values())
# Exact old source profile support wrappers have no direct Dart imports.
supports=[]
for r in json.loads(overlay.read('receipts/actual-native-admission.json'))['alternate_support_receipt']:
 supports.append(r)
save('swift-bridge-reuse-receipt.json',{'explicit_source_hashes':sourcepaths,'actual_bridge_header_closure':headers,'external_system_headers':sorted(external),'PRODUCT_conditional_hits':macro_hits,'original_swift_commands_byte_identical':True,'graph_dirty_swift_slots':swift,'same_native_source_ports':swiftrows,'support_identity_manifest':supports,'reuse_scope':'static exact declaration/graph/native symbol evidence; pending corrected consumer ABI/link unless independently verified; no runtime claim'})
save('summary.json',{'old_release_verified_members':len(seen),'corrected_graph_slots':3031,'unchanged_scanned':len(scan),'extra_dart_hits':len(hits),'swift_actual_objects':len(swiftrows),'source_headers_hashed':len(headers),'no_compilation_or_link':True})
print('REUSE_AUDIT',len(scan),len(hits),len(swiftrows),len(headers),flush=True)
