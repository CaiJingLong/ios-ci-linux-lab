#!/usr/bin/env python3
"""Metadata-only actual same-pin SwiftUI/Translation/SwiftCore import evidence.
Read only existing public Flutter artifact import inventory, never system SDK/binary."""
import pathlib,sys,json,hashlib,collections,subprocess,shutil,re
meta,trace,consumer,out=map(pathlib.Path,sys.argv[1:])
raw=json.loads((meta/'public-import-contract.json').read_text());assert raw['engine']=='95122026668d749d712dbdb069255e7385e5029f' and raw['release']=='3.50.3' and raw['claims']['official_binary_used_for_inventory_only']
assert len(raw['records'])==2
trace_json=json.loads((trace/'trace-native-readback.json').read_text());assert trace_json['native_swift']['sha256']=='5bc2e5bc7fcf96f512a9e9a88ed676ff6122e2c74d8820cb9941bed289a9c1d5'
consumer_json=json.loads((consumer/'summary.json').read_text())
ordinary=next(x['native'] for x in consumer_json['ordinary_probes'] if x['exit']==0);assert ordinary['sha256']=='90a3c9f7827037850544f8fa5fbe94aafcb9be2b7d99544e1425e9f880c42aa2'
requested=sorted(set(trace_json['native_swift']['native_undefined']+trace_json['native_objc_wrapper']['native_undefined']+ordinary['native_undefined']))
result={'source':'exact already measured official Flutter 3.50.3 release metadata, no framework binary or SDK fetched','engine':raw['engine'],'source_artifact_id':18290682046,'trace_native_artifact':18333022149,'ordinary_native_artifact':18333021039,'variants':{}}
demangler=shutil.which('swift-demangle');print('DEMANGLE_TOOL',demangler,flush=True)
def demangle(s):
 if not demangler or not s.startswith(('_$s','_$S','$s')):
  return None
 q=subprocess.run([demangler,'--compact',s[1:] if s[0]=='_' else s],text=True,capture_output=True,timeout=10)
 return q.stdout.strip() if q.returncode==0 else None
for key,record in raw['records'].items():
 name='extension_safe' if 'extension_safe/' in key else 'normal'
 observed=record['observed_imports']
 rows=[];other=[]
 for symbol,entries in observed.items():
  providers={r['install_name'] for r in entries if r.get('install_name')}
  if any((re.search(r'/(SwiftUI|SwiftUICore)\.framework/',p) or 'Translation' in p) for p in providers):
   rows.append({'symbol':symbol,'demangled':demangle(symbol),'observations':entries})
  elif any(word in symbol for word in ('SwiftUI','Translation','UIHostingController','translationPresentation')):
   other.append({'symbol':symbol,'demangled':demangle(symbol),'observations':entries})
 actual={s:observed.get(s,[]) for s in requested}
 # An absence from the reference Flutter binary means no observation in this
 # inventory; not proof the system doesn't export it. Trace wrapper internal
 # calls and compatibility static force-load have different provider classes.
 assert rows
 loaded=[d for d in record['load_dylibs'] if (re.search(r'/(SwiftUI|SwiftUICore)\.framework/',d['install_name']) or 'Translation' in d['install_name'])]
 result['variants'][name]={'archive_member':key,'binary_sha256':record['binary_sha256'],'dylib_loads':loaded,'swiftui_translation_provider_symbols':rows,'other_mangling_mentions':other,'actual_trace_and_consumer_import_observations':actual}
 counts=collections.Counter()
 for row in rows:
  for p in {r.get('install_name') for r in row['observations']}:counts[p]+=1
 print('TRANSLATION_PROVIDER_COUNTS',name,dict(counts),flush=True)
 for row in rows:print('ACTUAL_SWIFTUI_TRANSLATION_IMPORT',name,json.dumps(row),flush=True)
 for row in other:print('ACTUAL_OTHER_TRANSLATION_OR_SWIFTUI_MANGLING',name,json.dumps(row),flush=True)
 print('ACTUAL_TRANSLATION_LOAD_COMMANDS',name,json.dumps(loaded),flush=True)
 for s,obs in actual.items():print('ACTUAL_TRACE_CONSUMER_PROVIDER_OBSERVATION',name,s,json.dumps(obs),flush=True)
(out/'translation-runtime-import-boundary.json').write_text(json.dumps(result,indent=2)+'\n')
print('SUMMARY',json.dumps({'variants':{n:{'native_sha256':v['binary_sha256'],'provider_entries':len(v['swiftui_translation_provider_symbols']),'trace_consumer_observed':sum(bool(x) for x in v['actual_trace_and_consumer_import_observations'].values()),'trace_consumer_unseen':sum(not x for x in v['actual_trace_and_consumer_import_observations'].values())} for n,v in result['variants'].items()},'claim':'metadata only, not SDK headers, Swift module, provider export catalog or runtime validation'}),flush=True)
