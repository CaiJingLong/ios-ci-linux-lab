import hashlib,zipfile,io,json,tarfile,subprocess,struct,sys,pathlib
work,out,ar=map(pathlib.Path,sys.argv[1:])
A=json.loads("[{\"id\":18446305793,\"name\":\"engine-3479-product-aot-closure-r1-1\",\"size_in_bytes\":26501827,\"digest\":\"sha256:dcaf5bc2264dfd17ac1742d2cc1c03960e2eb6f8fd10536cb66f5f6ddceaa20d\",\"run_id\":53249277593,\"head\":\"ac4565245ee1c7c19ba2098472beae6ecf24bb5c\"},{\"id\":18445393579,\"name\":\"engine-3479-product-aot-closure-r1-2\",\"size_in_bytes\":42314089,\"digest\":\"sha256:46cf4494689947816dc22bdc4ebfcf560d33f7f1539ce105d354a3e3760e9024\",\"run_id\":53249277593,\"head\":\"ac4565245ee1c7c19ba2098472beae6ecf24bb5c\"},{\"id\":18445348601,\"name\":\"engine-3479-product-aot-closure-r1-3\",\"size_in_bytes\":28607752,\"digest\":\"sha256:7a7855310bf0daed3a09c6a579d9c9b80877f492b9ddfeb91d41559cdfa1a17a\",\"run_id\":53249277593,\"head\":\"ac4565245ee1c7c19ba2098472beae6ecf24bb5c\"},{\"id\":18444739246,\"name\":\"engine-3479-product-aot-closure-r1-0\",\"size_in_bytes\":29967423,\"digest\":\"sha256:c6307bc4dcd0ad6fed9e689d7e14e6c444720120adcbafb682b8975a1b1e7f1b\",\"run_id\":53249277593,\"head\":\"ac4565245ee1c7c19ba2098472beae6ecf24bb5c\"},{\"id\":18444444823,\"name\":\"control\",\"size_in_bytes\":2177695,\"digest\":\"sha256:476e20ccd665e9167d328e904f476dd74e985a1dc8bb30c75167b56a1bf5e4db\",\"run_id\":53248878993,\"head\":\"f2ce3a427226dd79a7c5ee9191a2400b2f51fb41\"}]")
graphref=json.loads("{\"id\":18446345175,\"size_in_bytes\":1449757,\"digest\":\"sha256:16f2554e1f6e006f1af91ef144abf3fa53d99eff7468ac464889ceb4e2b1e595\",\"run_id\":53248317688,\"head\":\"db73f7580af80e596a78a3d8f4a3d2d42401a1cc\"}")
def sha(x):return hashlib.sha256(x).hexdigest()
def get(a):
 b=(work/(str(a['id'])+'.zip')).read_bytes();assert len(b)==a['size_in_bytes'] and sha(b)==a['digest'].split(':')[1]
 z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None
 return z
def macho(b):
 h=struct.unpack_from('<8I',b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==1;off=32;vs=[]
 for i in range(h[4]):
  c,n=struct.unpack_from('<II',b,off);assert n>=8 and off+n<=32+h[5]
  if c==0x32:vs.append(struct.unpack_from('<III',b,off+8))
  off+=n
 assert off==32+h[5] and len(vs)==1 and vs[0][:2]==(2,0xf0000)
 return vs[0]
gz=get(graphref)
delta={r['target']:r for r in json.loads(gz.read('target-delta.json'))};graph=json.loads(gz.read('product-graph-delta.json'))
archive_order=graph['product_archives_members']['obj/flutter/third_party/dart/runtime/libdart_aotruntime.a']
ids={};lane_results=[];allrows={};same_map=None;version=None
for a in A:
 z=get(a)
 if a['name']=='control':
  rows=json.loads(z.read('product-object-receipts.json'))
  assert len(rows)==2
  for r in rows:
   n=r['target'].rsplit('.',2)[1];rb=z.read(n+'.product.bc');nb=z.read(n+'.product.native.o')
   assert sha(rb)==r['raw_sha256'] and len(rb)==r['raw_bytes'];assert sha(nb)==r['native_sha256'] and len(nb)==r['native_bytes'];macho(nb)
   assert r['status']=='verified-product-object' and r['target'] not in allrows
   allrows[r['target']]=r;ids[r['target']]=a['id'];assert '-DPRODUCT' in r['exact_argv'] and '-DSUPPORT_PERFETTO' not in r['exact_argv']
  (out/"controls").mkdir(exist_ok=True)
  for r in rows:
   n=r['target'].rsplit('.',2)[1]
   for k in (n+'.product.bc',n+'.product.native.o'):
    (out/"controls"/k).write_bytes(z.read(k))
  (out/"controls"/"product-object-receipts.json").write_bytes(z.read('product-object-receipts.json'))
  (out/"controls"/"dart.features.json").write_bytes(z.read('dart.features.json'))
  continue
 idx=int(a['name'].rsplit('-',1)[1]);mp=json.loads(z.read('product-aot-target-map.json'))
 if same_map is None:same_map=mp
 else:assert mp==same_map
 s=json.loads(z.read('product-aot-lane-summary.json'));rows=json.loads(z.read('product-aot-object-receipts.json'));assert s['lane']==idx and s['planned']==s['verified']==70 and s['failed']==[]
 assert len(rows)==70 and {r['target'] for r in rows}==set(mp['lanes'][idx])
 p=z.read('verified-product-aot.tar.zst');assert len(p)==s['packed']['packed_bytes'] and sha(p)==s['packed']['packed_sha256']
 q=subprocess.run(['zstd','-dc'],input=p,capture_output=True,check=True);tbytes=q.stdout;assert sha(tbytes)==s['packed']['tar_sha256'] and len(tbytes)==s['packed']['tar_bytes']
 with tarfile.open(fileobj=io.BytesIO(tbytes)) as tf:
  items=tf.getmembers();assert len(items)==140 and all(x.isfile() for x in items);assert {x.name for x in items}=={k+'/'+r['target'] for k in ('raw','native') for r in rows}
  for r in rows:
   t=r['target'];assert t not in allrows;assert r['status']=='verified-product-object' and '-DPRODUCT' in r['actual_argv'] and '-DSUPPORT_PERFETTO' not in r['actual_argv'] and '-DDART_SHARED_LIB' not in r['actual_argv']
   assert r['normalized_argv_sha256']==delta[t]['new_command_sha256']
   rb=tf.extractfile('raw/'+t).read();nb=tf.extractfile('native/'+t).read()
   assert len(rb)==r['raw_bytes'] and sha(rb)==r['raw_sha256'];assert len(nb)==r['native_bytes'] and sha(nb)==r['native_sha256'];macho(nb)
   if r['raw_kind']=='llvm-bitcode':assert rb[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b')
   else:macho(rb)
   allrows[t]=r;ids[t]=a['id']
   if t in archive_order:
    for k,b in [('raw',rb),('native',nb)]:
     dest=work/'members'/k/t;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
 d=out/('lane-'+str(idx));d.mkdir()
 for f in ['verified-product-aot.tar.zst','product-aot-object-receipts.json','product-aot-target-map.json','product-aot-lane-summary.json','dependency-pins.json','source-port-total.diff']:
  (d/f).write_bytes(z.read(f))
 if 'version-cc-receipt.json' in z.namelist():
  version=json.loads(z.read('version-cc-receipt.json'));v=z.read('version.cc');assert version['matches_existing_app_version'] and version['generated_sha256']==sha(v) and b'0451907c2eaa8467e848c0067bfe8ed4' in v
  (d/'version.cc').write_bytes(v);(d/'version-cc-receipt.json').write_bytes(z.read('version-cc-receipt.json'))
 lane_results.append({'lane':idx,'id':a['id'],'zip_bytes':a['size_in_bytes'],'zip_sha256':a['digest'][7:],'packed':s['packed'],'raw_bytes':sum(r['raw_bytes'] for r in rows),'native_bytes':sum(r['native_bytes'] for r in rows),'verified_count':70})
 print('VERIFIED_LANE',idx,70,'actual payload files',140,flush=True)
 del z,p,q,tbytes
assert set(allrows)==set(same_map['all_aot_objects']) and len(allrows)==282 and version
order=same_map['archive_ordered_members'];assert order==graph['product_archives_members']['obj/flutter/third_party/dart/runtime/libdart_aotruntime.a'] and len(order)==4
res={'all_282':len(allrows),'unique_raw_sha':len({r['raw_sha256'] for r in allrows.values()}),'unique_native_sha':len({r['native_sha256'] for r in allrows.values()}),'total_raw_bytes':sum(r['raw_bytes'] for r in allrows.values()),'total_native_bytes':sum(r['native_bytes'] for r in allrows.values()),'lanes':sorted(lane_results,key=lambda r:r['lane']),'version':version,'archive_members_ordered':[{'target':t,'artifact':ids[t],'native_sha256':allrows[t]['native_sha256'],'native_bytes':allrows[t]['native_bytes'],'raw_sha256':allrows[t]['raw_sha256'],'raw_bytes':allrows[t]['raw_bytes']} for t in order]}
for f in ['product-graph-delta.json','target-delta.json','product/libFlutter.dylib.rsp.exact-in_newline','product/original-link-archives.json']:
 (out/f.replace('/','__')).write_bytes(gz.read(f))
(out/'product-aot-union-receipt.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
for kind in ['raw','native']:
 archive=out/('libdart_aotruntime.'+kind+'.a')
 members=[work/'members'/kind/t for t in order]
 assert len({p.name for p in members})==4
 subprocess.run([str(ar),'rcs',str(archive)]+list(map(str,members)),check=True)
 names=subprocess.check_output([str(ar),'t',str(archive)],text=True).splitlines()
 assert names==[p.name for p in members]
 for p in members:
  b=subprocess.check_output([str(ar),'p',str(archive),p.name]);assert b==p.read_bytes()
 res[kind+'_archive']={'sha256':sha(archive.read_bytes()),'bytes':archive.stat().st_size,'sequence':names}
(out/'product-aot-union-receipt.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print('AGGREGATE_RECEIPT '+json.dumps(res))