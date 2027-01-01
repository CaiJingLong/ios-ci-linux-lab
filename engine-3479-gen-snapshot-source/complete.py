import pathlib,json,sys,hashlib
p=pathlib.Path(sys.argv[1]);m=json.loads((p/'source-built-compiler-receipt.json').read_text())
v=(p/'gen-snapshot-version.txt').read_text();h=(p/'gen-snapshot-help.txt').read_text()
assert '3.13.7' in v and 'app-aot-macho-dylib' in h
m.update(actual_compiler_version_output=v,actual_compiler_exposes_macho_dylib_snapshot_kind=True,actual_output_licenses={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((p/'compiler/licenses').glob('*')) if f.is_file()})
assert m['actual_output_licenses']
(p/'source-built-compiler-receipt.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
print('OLD_GEN_SNAPSHOT_COMPILER_RECEIPT',json.dumps(m),flush=True)
