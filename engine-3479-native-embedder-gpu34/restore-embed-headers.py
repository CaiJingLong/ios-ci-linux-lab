#!/usr/bin/env python3
# Restore only exact source-generated header bytes already independently admitted.
import pathlib,sys,zipfile,json,hashlib
build,out,temp=map(pathlib.Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
receipt=[]
for aid,size,digest,name,headerhash in [[18383990079,519050,"281255b8e0ce85e5dbd88cd14d74c750015145dccde4291205c4a8fa5f0a1d82","entity_shaders","1a9506636862c02bd27d69ab9a817b7493e023f6e8cf49a98414583cf8f54dae"],[18383600841,102795,"ebd700f85483bd593f80d990dedf03642e149356a48ed87bf78e1ad042a2a7d7","modern_shaders","f3a5ebc5e244def4fa3d58767efa64a0cdc0bae3b6a944eca63b61e2e52cc444"],[18383865480,87349,"ee05fc8a47636b9fb2b083c0df233dc7f39f29e2c5ed0ce5086c6a5602b1a0fc","framebuffer_blend_shaders","a66eb6bc8d4ec7b8ec9a6f4e1e31a55166a7c293564e5f6a62549d9df02fb5d1"]]:
 p=temp/f"old-metal-{aid}.zip";b=p.read_bytes();assert len(b)==size and sha(b)==digest
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  m=json.loads(z.read("manifest.json"))
  assert m["engine"]=="89c39edfdfae2949f6806e4a315c0c08522238b7" and m["original_graph_artifact"]==18380045030 and m["status"]=="verified-generated-profile-native-and-raw" and m["generator_git_blob"]=="53e1dfc56a73e0b990189325f08a09e4783f4fd9"
  assert m["source"]==f"gen/flutter/impeller/entity/mtl/{name}.cc" and m["generated_header_sha256"]==headerhash
  header=z.read("generated/"+name+".h"); assert sha(header)==headerhash
  p=build/f"gen/flutter/impeller/entity/mtl/{name}.h";p.parent.mkdir(parents=True,exist_ok=True);assert not p.exists();p.write_bytes(header)
  receipt.append({"artifact_id":aid,"source_generated_header":str(p.relative_to(build)),"sha256":headerhash,"bytes":len(header)})
(out/"previous-shader-headers.json").write_text(json.dumps(receipt,indent=2)+"\n")
