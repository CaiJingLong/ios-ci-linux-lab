#!/usr/bin/env python3
import pathlib,re,sys,json,hashlib
w,out=map(pathlib.Path,sys.argv[1:]);loads=[];data=(w/'load').read_text()
for part in re.split(r'(?m)^Load command \d+\s*$',data):
 cmd=re.search(r'(?m)^\s*cmd (LC_(?:LOAD|LOAD_WEAK|REEXPORT|LOAD_UPWARD)_DYLIB)\s*$',part)
 if not cmd:continue
 name=re.search(r'(?m)^\s*name (.+?) \(offset \d+\)',part);curr=re.search(r'(?m)^\s*current version (\S+)',part);compat=re.search(r'(?m)^\s*compatibility version (\S+)',part)
 assert name and curr and compat
 install=name[1];base=install.rsplit('/',1)[-1].removesuffix('.dylib')
 # Darwin nm displays libobjc/libSystem/libc++ without actual install-name suffix.
 aliases={'libobjc.A':'libobjc','libSystem.B':'libSystem','libc++.1':'libc++'}
 base=aliases.get(base,base)
 loads.append({'command':cmd[1],'install_name':install,'provider_basename':base,'current_version':curr[1],'compatibility_version':compat[1],'weak_load':cmd[1]=='LC_LOAD_WEAK_DYLIB'})
(out/'actual-load-commands.json').write_text(json.dumps(loads,indent=2)+'\n')
mapping={x['provider_basename']:x for x in loads};assert len(mapping)==len(loads)
symbols=[]
for l in (w/'nm').read_text().splitlines():
 m=re.match(r'^\s*\(undefined\)\s+(weak )?external\s+(\S+)\s+\(from (.+?)\)\s*$',l)
 assert m,l
 assert m[3] in mapping,(m[3],mapping.keys())
 symbols.append({'symbol':m[2],'weak_reference':bool(m[1]),**mapping[m[3]]})
assert len(symbols)>80 and len({x['symbol'] for x in symbols})==len(symbols)
assert sum(x['weak_reference'] and x['provider_basename']=='_Translation_SwiftUI' for x in symbols)==2
x={'scope':'Actual linked exact Linux source objects, Apple-local SDK link numeric and public import facts only','input_artifact':18451814297,'input_zip_sha256':'ab9946e02d4d36dbe93ecd171e72ad9609cb56b9dc6850baa6f234030e11b511','linked_sha256':hashlib.sha256((w/'validated.dylib').read_bytes()).hexdigest(),'load_commands':loads,'symbols':symbols}
(out/'provider-facts.json').write_text(json.dumps(x,indent=2)+'\n')
print('ACTUAL_PROVIDER_FACTS',len(symbols),len(loads))
