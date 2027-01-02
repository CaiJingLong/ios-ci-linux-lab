"""Compare two actual GN/Ninja command graphs generated at identical paths.
This is a command/cache invalidation census, not a compile or link proof."""
import json,hashlib,re,shlex,sys
from pathlib import Path
out=Path(sys.argv[1])
sha=lambda b:hashlib.sha256(b).hexdigest()
def commands(path):
 data=path.read_bytes();result={}
 for line in data.decode().splitlines():
  try: a=shlex.split(line)
  except ValueError:
   if ' -c ' in line and ' -o ' in line:raise
   continue
  if '-c' not in a or '-o' not in a:continue
  target=a[a.index('-o')+1]
  if not target.endswith('.o'):continue
  if target in result:assert result[target]['command_sha256']==sha(line.encode()),target
  result[target]={'command_sha256':sha(line.encode()),'defines':sorted(x for x in a if x.startswith('-D')),'source':a[a.index('-c')+1]}
 assert result
 return result,sha(data)
def compare(prefix):
 l,lh=commands(out/('legacy-'+prefix+'-commands.txt'));p,ph=commands(out/('product-'+prefix+'-commands.txt'))
 common=set(l)&set(p);changed=sorted(k for k in common if l[k]['command_sha256']!=p[k]['command_sha256'])
 r={'legacy_file_sha256':lh,'product_file_sha256':ph,'legacy_compile_targets':len(l),'product_compile_targets':len(p),'new_targets':sorted(set(p)-set(l)),'removed_targets':sorted(set(l)-set(p)),'changed_commands':[{ 'target':k,'legacy':l[k],'product':p[k],'added_defines':sorted(set(p[k]['defines'])-set(l[k]['defines'])),'removed_defines':sorted(set(l[k]['defines'])-set(p[k]['defines']))} for k in changed],'unchanged_compile_command_count':len(common)-len(changed),'unchanged_targets':sorted(set(common)-set(changed))}
 return l,p,r
l,p,f=compare('framework');ld,pd,d=compare('dart')
for target in ['obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.class_table.o','obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.dart.o']:
 for before,after in [(l[target],p[target]),(ld[target],pd[target])]:
  assert '-DPRODUCT' not in before['defines'] and '-DPRODUCT' in after['defines'] and '-DDART_PRECOMPILED_RUNTIME' in after['defines']
  assert '-DSUPPORT_PERFETTO' in before['defines'] and '-DSUPPORT_PERFETTO' not in after['defines']
  assert before['command_sha256']!=after['command_sha256']
historical=json.loads((out/'historical-canonical-map.json').read_text());allslots={x['target'] for x in historical['targetmap']};assert len(allslots)==3077
both=set(l)&set(p)
census={'historical_slots':len(allslots),'historical_slots_with_both_compile_commands':len(allslots&both),'historical_compile_commands_changed':sorted(k for k in allslots&both if l[k]['command_sha256']!=p[k]['command_sha256']),'historical_slots_absent_from_product_compile_commands':sorted((allslots&set(l))-set(p)),'historical_slots_not_identified_by_ordinary_compile_parse':sorted(allslots-set(l))}
result={'profile_change':{'dart_runtime_mode':'release','dart_lib_export_symbols':False},'framework':f,'dart_aotruntime':d,'historical_selected_target_census':census,'scope':'ordinary -c/-o compile commands only; Swift, generated actions, archive/RSP order, and transitive header dependencies require independent fresh graph proof. Never admit stale objects merely because one command hash matches.'}
(out/'product-graph-delta.json').write_text(json.dumps(result,indent=2)+'\n')
print('PRODUCT_GN_COMMAND_DELTA',json.dumps({k:{x:y for x,y in v.items() if x in ('legacy_compile_targets','product_compile_targets','unchanged_compile_command_count') or x.endswith('_sha256')}|{'changed_count':len(v['changed_commands']),'removed_count':len(v['removed_targets']),'new_count':len(v['new_targets'])} for k,v in [('framework',f),('dart_aotruntime',d)]},sort_keys=True))
print('HISTORICAL_SLOT_CENSUS',json.dumps({k:len(v) if isinstance(v,list) else v for k,v in census.items()},sort_keys=True))
