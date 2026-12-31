#!/usr/bin/env python3
"""Artifact-only source-port closure proof; no source compiler or placeholder libraries."""
import hashlib,json,pathlib,re,struct,subprocess,sys,zipfile
work,out = map(pathlib.Path,sys.argv[1:])
tools=work/"clang/bin"
members=work/"members";members.mkdir(exist_ok=True)
items=[
 ("consumer", "flutter_framework_source.vsync_waiter_ios.o", "30a3007e4ded5c64abb56dc1a3e62b21f927eaf91b658dcc9e680f3a0b894492", "modified-consumer-port-profile"),
 ("vsync", "FlutterVSyncClient.o", "7fc4e44bdb630ec8e3fa2b92ce77b03e74ce3523d74a3548c87eab53309aa0d0", "objc-source-port"),
 ("display", "FlutterDisplayLinkManager.o", "dde16dc4b0779d0bfd04f3af43fd82452ee438ba04d646f07dcd674be62721fe", "objc-source-port"),
 ("taskrunner", "flutter_engine_bindings.FlutterFMLTaskRunner.o", "5876613021a07f3dd31ae01103a60f6d89065578808ec1a05890ebe97b6d6086", "exact-original-retained"),
 ("tracing", "flutter_engine_bindings.FlutterTracing.o", "211a0e71bb24d1edb168047f52fddc6d7fa3596e5d2409bb6ceb348cb78417e8", "exact-original-retained"),
]
def sha(b):return hashlib.sha256(b).hexdigest()
def macho(b):
 assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c)
 assert struct.unpack_from('<I',b,12)[0]==1
 n,sz=struct.unpack_from('<II',b,16);off=32;v=[]
 for _ in range(n):
  c,s=struct.unpack_from('<II',b,off)
  assert s>=8 and off+s<=32+sz
  if c==0x32: v.append(struct.unpack_from('<II',b,off+8))
  off+=s
 assert off==32+sz and v==[(2,0xf0000)],v
 return {"cpu":"ARM64","platform":2,"minimum":"15.0.0","filetype":"MH_OBJECT"}
def syms(p,label,flag):
 output=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(p)],text=True,timeout=30)
 (out/(p.name+"."+label+".txt")).write_text(output)
 return sorted({row.split()[0] for row in output.splitlines() if row.split()})
proof=[];paths=[]
for label,name,expected,scope in items:
 with zipfile.ZipFile(work/(label+".zip")) as z:
  found=[]
  for n in z.namelist():
   if pathlib.PurePosixPath(n).name==name and not n.endswith("/"):
    b=z.read(n)
    if sha(b)==expected:found.append((n,b))
  assert len(found)==1,(label,name,[n for n,_ in found])
  source,b=found[0]
 p=members/name;p.write_bytes(b);paths.append(p)
 proof.append({"label":label,"name":name,"scope":scope,"sha256":expected,"artifact_member":source,
               "platform":macho(b),"defined":syms(p,"defined","--defined-only"),"undefined":syms(p,"undefined","--undefined-only")})
 print("VERIFIED_REUSED_NATIVE_MEMBER",label,source,expected,flush=True)
ref={m["label"]:m for m in proof}
edges=[("consumer","vsync","_OBJC_CLASS_$_FlutterVSyncClient"),
       ("consumer","taskrunner","_OBJC_CLASS_$_FlutterFMLTaskRunner"),
       ("vsync","tracing","_OBJC_CLASS_$_FlutterTracing")]
for a,b,s in edges:
 assert s in ref[a]["undefined"],(a,s)
 assert s in ref[b]["defined"],(b,s)
assert "_OBJC_CLASS_$_FlutterDisplayLinkManager" in ref["display"]["defined"]
# An honest strict link will stop at genuine system/core Engine dependencies.
# Three exact real linker trials demonstrate the class edges, without synthetic
# TBD/system libraries, dynamic_lookup, weak linking tricks or source recompiles.
def strict(label,objects):
 result=subprocess.run([str(tools/"ld64.lld"),"-arch","arm64","-platform_version","ios","15.0","15.0",
      "-dylib","-install_name","@rpath/LabVSyncClosure.dylib","-undefined","error",
      "--error-limit=0","-o",str(work/(label+".dylib")),*map(str,objects)],text=True,capture_output=True,timeout=60)
 log=result.stdout+result.stderr
 (out/(label+"-strict-link.log")).write_text(log)
 errors=sorted(set(re.findall(r"undefined symbol:\s+(\S+)",log)))
 assert result.returncode!=0 and errors,(label,result.returncode,log[:3000])
 (work/(label+".dylib")).unlink(missing_ok=True)
 print("STRICT_LINK",label,"exit",result.returncode,"undefined",len(errors),flush=True)
 return {"exit":result.returncode,"undefined":errors}
baseline=strict("consumer-only",paths[:1])
middle=strict("consumer-plus-vsync",paths[:2])
complete=strict("all-five-native-members",paths)
a,b,c=[e[2] for e in edges]
assert a in baseline["undefined"] and b in baseline["undefined"]
assert a not in middle["undefined"] and b in middle["undefined"] and c in middle["undefined"]
assert set((a,b,c)).isdisjoint(complete["undefined"])
archive=out/"libFlutterVSyncPortProfileClosure.a"
ar=str(tools/"llvm-ar")
subprocess.run([ar,"--format=darwin","rcsD",str(archive),*map(str,paths)],check=True)
assert subprocess.check_output([ar,"t",str(archive)],text=True).splitlines()==[p.name for p in paths]
for p,item in zip(paths,proof):
 assert sha(subprocess.check_output([ar,"p",str(archive),p.name]))==item["sha256"]
summary={"schema":"artifact-only-vsync-source-port-closure-v1","canonical_credit":0,
 "original_compilation_count":0,"archive":{"name":archive.name,"sha256":sha(archive.read_bytes()),"members":proof},
 "actual_class_edges":[{"consumer":a,"provider":b,"symbol":s} for a,b,s in edges],
 "strict": {"consumer-only":baseline,"consumer-plus-vsync":middle,"all-five":complete},
 "limit":"Three real Objective-C class edges resolved in linker diagnostics. All-five remains a strict failed link on genuine system/core-engine undefined symbols; archive is mixed source-port plus original-object profile, no full integration or device runtime."}
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("VSync_ARTIFACT_CLOSURE_VERIFIED",len(proof),"members, 0 source builds; 3 class edges resolved, full strict exit",complete["exit"])
print("ARCHIVE_SHA256",summary["archive"]["sha256"])
