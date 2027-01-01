#!/usr/bin/env python3
"""Exact historical GN Dart version command, repeated output and snapshot hash independently verified."""
import json,pathlib,subprocess,sys,hashlib,re,shlex,os
checkout,build,plan,out=map(pathlib.Path,sys.argv[1:])
dart=checkout/"engine/src/flutter/third_party/dart"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(["git","-C",str(dart),*args],text=True).strip()
assert git("rev-parse","HEAD")=="416e33b0ffaef062a60ec966bb8c82ed2b83f128"
target="gen/flutter/third_party/dart/runtime/version.cc"
lines=[l for l in (plan/"ninja-commands.txt").read_text().splitlines() if "make_version.py" in l and "--output "+target in l]
assert len(lines)==1
cmd=shlex.split(lines[0]);assert cmd==["/usr/bin/python3","../../flutter/third_party/dart/tools/make_version.py","--quiet","--output",target,"--input","../../flutter/third_party/dart/runtime/vm/version_in.cc"]
expected_input=["app_snapshot.cc","app_snapshot.h","dart.cc","dart_api_impl.cc","datastream.h","image_snapshot.cc","image_snapshot.h","object.cc","object.h","raw_object.cc","raw_object.h","snapshot.cc","snapshot.h","symbols.cc","symbols.h"]
script=dart/"tools/make_version.py";import ast
tree=ast.parse(script.read_text());seen=[ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="VM_SNAPSHOT_FILES" for t in n.targets)]
assert seen==[expected_input]
paths=["tools/make_version.py","tools/utils.py","tools/VERSION","runtime/vm/version_in.cc"]+["runtime/vm/"+n for n in expected_input]
receipt=[]
for rel in paths:
 p=dart/rel;blob=git("rev-parse","HEAD:"+rel);assert blob==subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
 receipt.append({"repo_path":rel,"git_blob":blob,"sha256":sha(p),"bytes":p.stat().st_size})
md5=hashlib.md5()
for name in expected_input:md5.update((dart/"runtime/vm"/name).read_bytes())
snapshot=md5.hexdigest()
version=(dart/"tools/VERSION").read_text();assert re.search(r"(?m)^CHANNEL stable$",version) and re.search(r"(?m)^MAJOR 3$",version) and re.search(r"(?m)^MINOR 13$",version) and re.search(r"(?m)^PATCH 7$",version)
p=build/target;p.parent.mkdir(parents=True,exist_ok=True)
subprocess.run(cmd,cwd=build,check=True,timeout=60);first=p.read_bytes()
p.unlink();subprocess.run(cmd,cwd=build,check=True,timeout=60);assert p.read_bytes()==first
text=p.read_text();hash10=git("rev-parse","--short=10","HEAD");time=git("log","-n","1","--pretty=format:%cd")
assert snapshot in text and hash10 in text and time in text and "3.13.7" in text and "stable" in text and "{{" not in text
(out/"dart-version.generated.cc").write_bytes(first)
(out/"dart-version-generation-receipt.json").write_text(json.dumps({"historical_command":cmd,"working_directory":str(build),"inputs":receipt,"dart_revision":git("rev-parse","HEAD"),"git_short_hash":hash10,"commit_timestamp":time,"semantic_version":"3.13.7","snapshot_hash":snapshot,"independent_snapshot_hash_match":True,"deterministic_two_runs":True,"generated_source_path":target,"generated_source_sha256":sha(p),"source_template_git_blob":git("rev-parse","HEAD:runtime/vm/version_in.cc"),"stock_binary_or_version_source_used":False},indent=2)+"\n")
