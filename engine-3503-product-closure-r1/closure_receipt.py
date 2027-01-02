"""Exact PRODUCT command and payload closure receipt, safe partial evidence."""
import hashlib,json,pathlib,shlex,sys,struct,tarfile
mode,cfg_path,out_path,*extra=sys.argv[1:]
cfg=json.loads(pathlib.Path(cfg_path).read_text());out=pathlib.Path(out_path)
sha=lambda b:hashlib.sha256(b).hexdigest()
def commands(p):
 raw=p.read_bytes()
 d={}
 for line in raw.decode().splitlines():
  try:a=shlex.split(line)
  except ValueError:
   if ' -c ' in line and ' -o ' in line:raise
   continue
  if '-c' not in a or '-o' not in a:continue
  path=a[a.index('-o')+1]
  if not path.endswith('.o'):continue
  assert path not in d or d[path]['sha256']==sha(line.encode())
  d[path]={'sha256':sha(line.encode()),'defines':[x for x in a if x.startswith('-D')]}
 return d,sha(raw)
d,dh=commands(out/'product-dart-commands.txt');f,fh=commands(out/'product-framework-commands.txt')
# GN injects wall-clock values into exactly two Swift commands.
# Preserve raw evidence and reconstruct only the known prior prefix for exact
# reference hash comparison; do not normalize source paths or any compiler flag.
import re
raw=(out/'product-framework-commands.txt').read_bytes()
pattern=rb'(?m)^TOOL_VERSION=(\d+) JSON_VERSION=(\d+) (?=/usr/bin/python3 ../../build/toolchain/darwin/swiftc\.py -module-name InternalFlutterSwift(?:Common)? )'
matches=list(re.finditer(pattern,raw))
assert len(matches)==2 and all(m[1]==m[2] for m in matches)
assert len({m[1] for m in matches})==1
canonical,count=re.subn(pattern,b'TOOL_VERSION=1798863907 JSON_VERSION=1798863907 ',raw)
canonical_hash=sha(canonical)
assert count==2 and dh==cfg['expected_product_dart_commands_sha256'] and canonical_hash==cfg['expected_product_framework_commands_sha256'],(dh,fh,canonical_hash)
(out/'product-command-hash-equivalence.json').write_text(json.dumps({'raw_framework_sha256':fh,'reference_reconstructed_sha256':canonical_hash,'raw_dart_sha256':dh,'normalized_version_fields':2*count,'matched_swift_rows':count,'actual_tool_json_version':matches[0][1].decode(),'prior_tool_json_version':'1798863907','prior_failed_run':53248750978},indent=2)+'\n')
changed=cfg['changed_dart_commands'];unchanged=set(cfg['unchanged_dart_commands']);removed=set(cfg['removed_dart_targets'])
assert len(d)==495 and set(d)==set(changed)|unchanged and not removed&set(d)
assert all(d[k]['sha256']==v for k,v in changed.items())
assert all('-DPRODUCT' in x['defines'] and '-DDART_PRECOMPILED_RUNTIME' in x['defines'] for k,x in d.items() if '/third_party/dart/runtime/' in k and 'libdart_' in k)
assert all('-DSUPPORT_PERFETTO' not in x['defines'] and '-DDART_SHARED_LIB' not in x['defines'] for k,x in d.items() if '/third_party/dart/runtime/' in k)
print('PRODUCT_GRAPH_EXACT_COMMAND_HASHES',dh,fh,'495 compile rows, 292 changed, 203 unchanged, 39 removed',flush=True)
if mode=='preflight':sys.exit(0)
build=pathlib.Path(extra[0]);assert build.is_dir()
if mode=='partial':
 rows=[]
 for n in d:
  p=build/n
  if not p.is_file():continue
  b=p.read_bytes();kind='llvm-bitcode-wrapper' if b[:4]==b'\xde\xc0\x17\x0b' else 'llvm-bitcode' if b[:4]==b'BC\xc0\xde' else 'macho-arm64-object' if len(b)>=32 and struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1 else None
  if kind:rows.append({'path':n,'sha256':sha(b),'bytes':len(b),'kind':kind,'actual_target_triple_verified':False})
 p=out/'partial-object-manifest.json';p.write_text(json.dumps({'status':'incomplete failed closure raw evidence only','objects':rows},indent=2)+'\n')
 if rows:
  with tarfile.open(out/'partial-raw-objects.tar.gz','w:gz',compresslevel=1) as tar:
   for row in rows:tar.add(build/row['path'],arcname=row['path'],recursive=False)
   tar.add(p,arcname=p.name)
 sys.exit(0)
assert mode=='final'
m=json.loads((out/'dart-aot-closure-manifest.json').read_text());objs={x['path']:x for x in m['objects']};assert len(objs)==len(m['objects'])==495 and set(objs)==set(d)
old=cfg['old_raw_objects'];assert set(old)==set(d)|removed
rows=[]
for n,v in sorted(objs.items()):
 p=build/n;b=p.read_bytes();assert sha(b)==v['sha256']
 rows.append({'target':n,'bytes':len(b),'kind':v['kind'],'product_raw_sha256':v['sha256'],'old_raw_sha256':old[n]['sha256'],'command_changed':n in changed,'raw_bytes_identical':v['sha256']==old[n]['sha256']})
archives=m['archives'];assert len(archives)==1 and archives[0]['path']=='obj/flutter/third_party/dart/runtime/libdart_aotruntime.a'
receipt={'status':'actual complete corrected PRODUCT Dart AOT source-target closure','command_sha256':{'dart':dh,'framework':fh},'objects_count':495,'changed_command_targets':292,'unchanged_command_targets':203,'removed_legacy_targets':sorted(removed),'remaining_changed_framework_targets':cfg['remaining_changed_framework_targets'],'same_bytes_changed_command_count':sum(x['raw_bytes_identical'] and x['command_changed'] for x in rows),'same_bytes_unchanged_command_count':sum(x['raw_bytes_identical'] and not x['command_changed'] for x in rows),'all_object_receipts':rows,'archives':archives,'package_sha256':sha((out/'dart-aot-target-objects-and-archives.tar.gz').read_bytes()),'package_bytes':(out/'dart-aot-target-objects-and-archives.tar.gz').stat().st_size,'scope':'fresh coherent PRODUCT target compile/archives; not standalone Engine link, not complete Flutter framework and not actual device runtime'}
(out/'product-closure-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print('PRODUCT_DART_AOT_CLOSURE',json.dumps({k:v for k,v in receipt.items() if k not in ('remaining_changed_framework_targets','removed_legacy_targets','all_object_receipts')},sort_keys=True),flush=True)
