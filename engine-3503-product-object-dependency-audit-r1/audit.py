"""Read exact prior native selection objects only; no compile or link.
Object debug paths/symbol references are evidence of observed use, not proof
that omitted/stripped metadata excludes all ABI-sensitive inline uses.
"""
import collections,concurrent.futures,hashlib,io,json,pathlib,re,struct,subprocess,sys,tarfile,zipfile
work,out,llvm,depzip=map(pathlib.Path,sys.argv[1:]);work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
repo='https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/'
cache=repo+'lab-engine-v3.50.3-pure-linux-build-cache-r1/'
native=repo+'lab-engine-v3.50.3-pure-linux-native-objects-r1/'
def fetch(url,name,expected,size=None):
 assert re.fullmatch(r'[0-9a-f]{64}',expected),name
 p=work/name;subprocess.run(['curl','-fLsS','--retry','2','--max-time','300',url,'-o',str(p)],check=True)
 b=p.read_bytes();assert sha(b)==expected and (size is None or len(b)==size),name
 return b
canonical=json.loads(fetch(cache+'current-cache-canonical-target-map.json','canonical.json','effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d'))
selection=json.loads(fetch(native+'pure-linux-native-replay-selection.json','selection.json','29f04c80021f26c301ec28a3ed127951a1a726e039fb8ac803270b958c2e1da9'))
assert sha(depzip.read_bytes())=='1e4a67bed7318fb16a96b13e305ee5d90a8572384a5c4ae75d16489ef4cd86ed'
with zipfile.ZipFile(depzip) as z:
 assert z.testzip() is None
 summary=json.loads(z.read('dependency-audit-summary.json'))
 static=json.loads(z.read('static-source-census.json'))
unknown=set(summary['unknown_preprocessor_targets'])&set(static)
missing={n for n,v in static.items() if v['status']!='source-scanned'}
assert len(unknown)==99 and len(missing)==242
scope=unknown|missing;assert len(scope)==341
prior=selection['all_selection'];unselected=sorted(scope-set(prior))
assert len(unselected)==4 and all('impeller/renderer/' in n and ('compute' in n or 'threadgroup' in n or 'prefix_sum' in n) for n in unselected)
targets={n:prior[n] for n in sorted(scope&set(prior))};assert len(targets)==337
wanted={v['native'] for v in targets.values()};payload_dir=work/'objects';payload_dir.mkdir(exist_ok=True)
found={}
def scan_tar(data,asset):
 with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
  for m in tar:
   if not m.isfile():continue
   # Public replay caches use object basename = SHA; do not read unrelated payloads.
   n=pathlib.PurePosixPath(m.name).name
   h=n.split('.')[0]
   if h not in wanted:continue
   b=tar.extractfile(m).read();assert sha(b)==h,(asset,m.name)
   if h not in found:
    (payload_dir/(h+'.o')).write_bytes(b);found[h]={'asset':asset,'member':m.name,'bytes':len(b)}
for item in canonical['original_shards']:
 if not item['essential']:continue
 if set(found)==wanted:break
 b=fetch(cache+item['asset'],item['asset'],item['zip_sha256'],item['zip_bytes'])
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None
  t=z.read('verified-retained-link-inputs.tar.gz');assert sha(t)==item['inner_sha256']
  scan_tar(t,item['asset'])
 print('OBJECT_CACHE_PROGRESS',item['asset'],len(found),len(wanted),flush=True)
if set(found)!=wanted:
 b=fetch(native+'pure-linux-selected-native-objects.tar.gz','native-companion.tar.gz','95fcec3d94cd95ce78f177b7394cb42e6e86629e1fee6d3bd6d05a5bcdd6831d',22540616)
 scan_tar(b,'pure-linux-selected-native-objects.tar.gz')
if set(found)!=wanted:
 b=fetch(cache+'current-cache-canonical-fallback-objects.tar.gz','canonical-fallback.tar.gz','7886650af461c8ca26cad0ac32bdacb35972d2cfcb7e3280f3bb2756cd85ddf2',37051872)
 scan_tar(b,'current-cache-canonical-fallback-objects.tar.gz')
print('OBJECT_REHYDRATION',len(found),len(wanted),flush=True)
def dwarf_paths(text):
 dirs={};files=[];pending=None
 for line in text.splitlines():
  if 'debug_line[' in line:dirs={}
  m=re.search(r'include_directories\[\s*(\d+)\]\s*=\s*"([^"]+)"',line)
  if m:dirs[int(m[1])]=m[2];continue
  if re.search(r'file_names\[\s*\d+\]',line):pending=None;continue
  m=re.search(r'^\s*name:\s*"([^"]+)"',line)
  if m:pending=m[1];continue
  m=re.search(r'^\s*dir_index:\s*(\d+)',line)
  if m and pending is not None:
   files.append(str(pathlib.PurePosixPath(dirs.get(int(m[1]),''))/pending));pending=None
 return sorted(set(files))
def one(n):
 v=targets[n];h=v['native'];row={'target':n,'prior_selected_native_sha256':h,'profile':v['profile'],'scope_group':'unknown-dependency-user' if n in unknown else 'prior-missing-source','prior_shader_embed_replacement_expected':'/embed_mtl_' in n}
 if h not in found:return {**row,'status':'prior-native-payload-unavailable-in-verified-cache'}
 p=payload_dir/(h+'.o');b=p.read_bytes();assert sha(b)==h
 if len(b)<32 or struct.unpack_from('<II',b)!=(0xfeedfacf,0x0100000c) or struct.unpack_from('<I',b,12)[0]!=1:return {**row,'status':'unexpected-payload-format','source':found[h]}
 row['source']=found[h]
 nm=subprocess.run([str(llvm/'llvm-nm'),'--undefined-only','--demangle',str(p)],capture_output=True,text=True,timeout=60)
 assert nm.returncode==0,(n,nm.stderr)
 syms=[x.strip() for x in nm.stdout.splitlines() if x.strip()]
 dart=[x for x in syms if re.search(r'\b(?:dart::|_?Dart_)',x)]
 core=[x for x in dart if 'dart::' in x and not any(y in x for y in ('dart::bin::','dart::platform::'))]
 line=subprocess.run([str(llvm/'llvm-dwarfdump'),'--debug-line',str(p)],capture_output=True,text=True,timeout=90)
 paths=dwarf_paths(line.stdout) if line.returncode==0 else []
 vm=[p for p in paths if re.search(r'(?:^|/)third_party/dart/runtime/vm/|(?:^|/)dart/runtime/vm/',p)]
 internals=[p for p in paths if re.search(r'(?:^|/)dart/runtime/(?:bin|platform|vm|lib)/',p)]
 info_vm=[];class_hits=[];info_rc=None
 if n in unknown:
  info=subprocess.run([str(llvm/'llvm-dwarfdump'),'--debug-info',str(p)],capture_output=True,text=True,timeout=120)
  info_rc=info.returncode
  if info.returncode==0:
   for ln in info.stdout.splitlines():
    if 'DW_AT_decl_file' in ln and re.search(r'(?:^|/)dart/runtime/vm/',ln):info_vm.append(ln.strip())
    if 'DW_AT_name' in ln and re.search(r'CidIndexedTable|ClassTable',ln):class_hits.append(ln.strip())
 return {**row,'status':'actual-native-inspected','actual_bytes':len(b),'undefined_symbols_count':len(syms),'dart_undefined_symbols':dart,'dart_core_cpp_undefined_candidates':core,'dwarf_line_exit':line.returncode,'dwarf_line_paths_count':len(paths),'dwarf_line_paths':paths,'dwarf_observed_internal_paths':internals,'dwarf_vm_core_paths':vm,'dwarf_info_exit':info_rc,'dwarf_info_vm_core_paths':sorted(set(info_vm)),'dwarf_class_table_tokens':sorted(set(class_hits)),'warning':'absent debug paths are not proof of no source/header access' if not paths else None}
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for x in pool.map(one,sorted(targets)):
  rows.append(x)
  if len(rows)%50==0:print('OBJECT_INSPECT_PROGRESS',len(rows),'/',len(targets),flush=True)
results={'scope':'historical selected native object evidence; 99 incomplete dependency users and 242 missing/generated static source rows, excluding four test-only compute rows; no relink or compile','requested_scope':341,'prior_selected_targets':337,'explicit_excluded_test_only':unselected,'rehydrated_unique_payloads':len(found),'wanted_unique_payloads':len(wanted),'status_counts':dict(collections.Counter(x['status'] for x in rows)),'no_debug_line_path_targets':[x['target'] for x in rows if x['status']=='actual-native-inspected' and not x.get('dwarf_line_paths')],'actual_vm_core_debug_hits':[x['target'] for x in rows if x.get('dwarf_vm_core_paths') or x.get('dwarf_info_vm_core_paths') or x.get('dwarf_class_table_tokens')],'undefined_dart_core_cpp_candidates':[{'target':x['target'],'symbols':x.get('dart_core_cpp_undefined_candidates')} for x in rows if x.get('dart_core_cpp_undefined_candidates')],'missing_payload_targets':[x['target'] for x in rows if x['status']!='actual-native-inspected'],'known_historical_embed_candidates':[x['target'] for x in rows if x['prior_shader_embed_replacement_expected']],'records':rows}
(out/'object-dependency-audit.json').write_text(json.dumps(results,indent=2)+'\n')
print('OBJECT_DEPENDENCY_AUDIT',json.dumps({k:v for k,v in results.items() if k not in ('records','no_debug_line_path_targets','undefined_dart_core_cpp_candidates')},sort_keys=True),flush=True)
