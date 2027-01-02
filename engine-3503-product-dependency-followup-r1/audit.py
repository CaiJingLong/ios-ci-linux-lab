"""Exact corrected graph dependency-only audit. No compile or link.
Strict clang -M dependencies are measured where headers resolve. Missing
generated/SDK edges are kept explicitly, with -MG fallback never promoted.
"""
import collections,concurrent.futures,gzip,hashlib,json,pathlib,re,shlex,subprocess,sys
mode,cfg_path,headers_path,out_path,build_path,clang_path=sys.argv[1:]
cfg=json.loads(pathlib.Path(cfg_path).read_text());changed=json.loads(pathlib.Path(headers_path).read_text())
out=pathlib.Path(out_path).resolve();build=pathlib.Path(build_path).resolve();src=build.parent.parent;clang=pathlib.Path(clang_path).absolute()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert clang.name=='clang' and clang.is_file()
r=json.loads((out/'product-rsp-census.json').read_text());assert r['expanded_unique_link_slots']==3038 and r['direct_ordered_filelist_sha256']=='1110718fc92542ab767e3270c63e6470f8834eaeeebd56af126bdb0fbad80c2a'
rows={}
for line in (out/'product-framework-commands.txt').read_text().splitlines():
 try:a=shlex.split(line)
 except ValueError:
  if ' -c ' in line and ' -o ' in line:raise
  continue
 if '-c' not in a or '-o' not in a:continue
 n=a[a.index('-o')+1]
 if not n.endswith('.o'):continue
 assert n not in rows or rows[n][0]==line
 rows[n]=(line,a)
expanded=set(r['ordered_expanded']);aot=set(cfg['changed_dart_commands'])|set(cfg['unchanged_dart_commands']);io=set(cfg['remaining_changed_framework_targets'])
assert len(aot)==495 and len(io)==109 and not aot&io and aot|io<=expanded
remaining=expanded-aot-io;unparsed=remaining-set(rows)
assert len(remaining)==2434 and len(unparsed)==11
dart_users={n for n in remaining&set(rows) if any(x.startswith('-I') and 'third_party/dart/runtime' in x for x in rows[n][1])}
assert len(dart_users)==222
assert all('-DPRODUCT' not in rows[n][1] and '-DSUPPORT_PERFETTO' not in rows[n][1] for n in remaining&set(rows))
previous=json.loads((pathlib.Path(headers_path).parent/'followup-targets.json').read_text())
initial=set(previous['unknown_unchanged'])
assert len(initial)==99 and initial<=dart_users
missing_thirdparty=set(previous['missing_thirdparty']);assert len(missing_thirdparty)==171 and missing_thirdparty<=remaining
assert len(previous['generated_shader'])==71
def source(n):return (build/rows[n][1][rows[n][1].index('-c')+1]).resolve()
def source_scan(n):
 p=source(n)
 if not p.is_file():return {'status':'missing/generated source','source':str(p)}
 try:s=p.read_text(errors='replace')
 except OSError:return {'status':'unreadable source','source':str(p)}
 direct=[];macro=[]
 for line in re.findall(r'(?m)^\s*#\s*(?:include|import|include_next)\s+([^\n]+)',s):
  m=re.match(r'\s*[<"]([^>"]+)[>"]',line)
  if m:direct.append(m[1])
  else:macro.append(line.strip())
 explicit=[x for x in direct if re.search(r'(?:^|/)vm/|(?:^|/)runtime/(?:vm|platform|lib)/',x)]
 return {'source':str(p),'source_sha256':sha(p.read_bytes()),'status':'source-scanned','direct_vm_candidates':explicit,'macro_include_unknowns':macro,'direct_dart_includes':[x for x in direct if 'dart' in x.lower()]}
if mode=='prepare':
 (out/'dependency-selected-commands.txt').write_text('\n'.join(rows[n][0] for n in sorted(initial))+'\n')
 print('DEPENDENCY_AUDIT_INITIAL_TARGETS',len(initial),'AOT',len(aot),'IO',len(io),'other Dart include users',len(dart_users),flush=True)
 sys.exit(0)
assert mode=='scan'
static={n:source_scan(n) for n in sorted(missing_thirdparty)}
explicit={n for n,v in static.items() if v.get('direct_vm_candidates')}
selected=initial|explicit
print('DEPENDENCY_STATIC_SCAN',len(static),'missing/unreadable',sum(x['status']!='source-scanned' for x in static.values()),'explicit direct candidates',len(explicit),'preprocessor selected',len(selected),flush=True)
(out/'static-source-census.json').write_text(json.dumps(static,indent=2)+'\n')
depdir=out/'dependency-records';depdir.mkdir(exist_ok=True)
def normalize(p):
 q=(build/p).resolve()
 try:return 'src/'+str(q.relative_to(src))
 except ValueError:return str(q)
def one(n):
 line,a=rows[n];exe=pathlib.Path(a[0]).absolute()
 assert exe.parent==clang.parent and exe.name in ('clang','clang++'),(n,exe)
 p=source(n)
 record={'target':n,'command_sha256':sha(line.encode()),'group':'aot' if n in aot else 'io' if n in io else 'unchanged-framework-user','source':normalize(str(p)),'source_sha256':sha(p.read_bytes()) if p.is_file() else None}
 # Remove only original compilation output/dependency flags, preserve target,
 # language, macro and include configuration, with no shell invocation.
 args=[];i=0
 while i<len(a):
  if a[i] in ('-MF','-o','-MT','-MQ'):
   i+=2;continue
  if a[i] in ('-MMD','-MD','-c','-MP'):i+=1;continue
  args.append(a[i]);i+=1
 # A compiler dependency pass can warn about codegen-only flags; never
 # suppress real preprocessing/header errors.
 args.append('-Wno-unused-command-line-argument')
 key=sha(n.encode())[:20];dp=depdir/(key+'.d')
 attempts=[]
 for fallback in (False,True):
  cmd=args+['-M','-MF',str(dp),'-MT',n]+(['-MG'] if fallback else [])
  try:proc=subprocess.run(cmd,cwd=build,capture_output=True,timeout=80)
  except subprocess.TimeoutExpired:
   attempts.append({'mode':'fallback-MG' if fallback else 'strict-M','status':'timeout'});continue
  attempts.append({'mode':'fallback-MG' if fallback else 'strict-M','exit':proc.returncode,'stderr':proc.stderr.decode(errors='replace')[-5000:]})
  if proc.returncode==0 and dp.is_file():
   raw=dp.read_text().replace('\\\n',' ');rest=raw.split(':',1)[1]
   deps=shlex.split(rest,posix=True)
   observed=[normalize(d) for d in deps]
   missing=[d for d in deps if not (build/d).is_file()]
   internals=[d for d in observed if 'flutter/third_party/dart/runtime/' in d and 'flutter/third_party/dart/runtime/include/' not in d and d!=record['source']]
   hits={}
   for group,headers in changed.items():
    # Compare only compatibility SDK paths. Fallback unresolved names are
    # separately unknown, not treated as proven dependency users.
    hits[group]=sorted({d for d in observed if '/sdk/' in d and any(d.endswith('/'+h) for h in headers)})
   record.update({'dependency_status':'fallback-MG-incomplete' if fallback else 'strict-M-measured','dependency_count':len(observed),'dependency_record_sha256':sha(dp.read_bytes()),'dart_runtime_internal_deps':sorted(set(internals)),'public_profile_header_hits':hits,'unresolved_deps':missing,'attempts':attempts});return record
 record.update({'dependency_status':'failed-no-complete-dependency-record','attempts':attempts})
 return record
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for rec in pool.map(one,sorted(selected)):
  results.append(rec)
  if len(results)%50==0:print('DEPENDENCY_PROGRESS',len(results),'/',len(selected),flush=True)
counts=collections.Counter(x['dependency_status'] for x in results)
by_group={g:dict(collections.Counter(x['dependency_status'] for x in results if x['group']==g)) for g in ('aot','io','unchanged-framework-user')}
strict_internals=[x['target'] for x in results if x['group']=='unchanged-framework-user' and x['dependency_status']=='strict-M-measured' and x.get('dart_runtime_internal_deps')]
unknown=[x['target'] for x in results if x['dependency_status']!='strict-M-measured']
profile_consumers={g:[x['target'] for x in results if x['dependency_status']=='strict-M-measured' and x.get('public_profile_header_hits',{}).get(g)] for g in changed}
summary={'scope':'followup only 99 previously incomplete unchanged-target dependency rows and 171 previously unavailable thirdparty source scans; restored exact prior FlatBuffers headers; no object compilation','actual_rsp_sha256':r['direct_ordered_filelist_sha256'],'source_scan_rows':len(static),'prior_generated_shader_source_unknowns':previous['generated_shader'],'source_scan_success':sum(v['status']=='source-scanned' for v in static.values()),'source_scan_unknowns':[n for n,v in static.items() if v['status']!='source-scanned' or v.get('macro_include_unknowns')],'remaining_swift_objects_unparsed':sorted(unparsed),'explicit_VM_direct_candidates':sorted(explicit),'selected':len(selected),'counts':dict(counts),'groups':by_group,'strict_other_internal_Dart_runtime_users':strict_internals,'unknown_preprocessor_targets':unknown,'changed_public_profile_header_paths':changed,'strict_profile_header_consumers':profile_consumers,'warning':'Base-only dependency results do not establish equivalence of isolated Security/Thread/IO8 repair headers; missing or generated headers remain unknown; no global header replacement.'}
(out/'dependency-audit-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
with gzip.open(out/'dependency-audit-records.json.gz','wt',compresslevel=6) as f:json.dump(results,f)
print('DEPENDENCY_AUDIT_RESULT',json.dumps({k:v for k,v in summary.items() if k not in ('source_scan_unknowns','unknown_preprocessor_targets','strict_profile_header_consumers','remaining_swift_objects_unparsed')},sort_keys=True),flush=True)
