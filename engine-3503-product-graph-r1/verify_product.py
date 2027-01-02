"""Fail-closed proof of the actual PRODUCT-target LLVM IR; no device/link claim."""
import json,hashlib,re,sys
from pathlib import Path
folder=Path(sys.argv[1]);receipt=Path(sys.argv[2])
sha=lambda b:hashlib.sha256(b).hexdigest()
dart=folder/'libdart_vm_aotruntime.dart.o'
ct=folder/'libdart_vm_aotruntime.class_table.o'
r={}
for f in (dart,ct):
 ll=(folder/(f.name+'.ll')).read_text()
 assert 'target triple = "arm64-apple-ios15.0.0"' in ll
 r[f.name]={'bytes':f.stat().st_size,'sha256':sha(f.read_bytes()),'ir_sha256':sha(ll.encode())}
 if f==dart:
  # Actual product literal in the definition of Dart::FeaturesString.
  globals=[m.group(1) for m in re.finditer(r'^(@[^\s=]+)\s*=.*c"product\\00"',ll,re.M)]
  body=re.search(r'^define[^\n]*@_ZN4dart4Dart14FeaturesString[^\n]*\{\n(.*?)^\}',ll,re.M|re.S)
  assert globals and body,'actual product literal or FeaturesString definition absent'
  hits=[x for x in body.group(1).splitlines() if any(re.search(re.escape(g)+r'(?![A-Za-z0-9_.$])',x) for g in globals)]
  assert hits,'product literal not directly used by actual FeaturesString'
  r[f.name]['matched_product_literal_globals']=globals;r[f.name]['actual_FeaturesString_uses']=hits
 else:
  # PRODUCT suppresses developer-only class table output. Preserve exact
  # positive/negative symbols; no assumption that optimized template local
  # function survives as a named symbol.
  nm=(folder/(f.name+'.nm.txt')).read_text()
  assert 'AllocationProfilePrintJSON' not in nm and 'PrintToJSONObject' not in nm
  assert not re.search(r'CidIndexedTable[^\s]*UnboxedFieldBitmapEhPKc',nm), 'non-product allocation tracing/class-name columns'
  r[f.name]['developer_only_print_symbols_absent']=True
  r[f.name]['class_table_template_symbol_samples']=[x for x in nm.splitlines() if 'CidIndexedTable' in x][:25]
receipt.write_text(json.dumps({'status':'actual_product_objects_probed','target':'arm64-apple-ios15.0.0','objects':r,'engine_link_verified':False,'device_runtime_verified':False},indent=2)+'\n')
print('PRODUCT_TWO_OBJECTS_VERIFIED_NO_LINK_OR_RUNTIME',json.dumps(r))
