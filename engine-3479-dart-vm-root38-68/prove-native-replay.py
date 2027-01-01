#!/usr/bin/env python3
"""Re-lower selected previously verified old bitcode. No source recompile or new target credit."""
import pathlib,hashlib,json,sys,zipfile,subprocess,struct
archive,clang,tmp,report=map(pathlib.Path,sys.argv[1:])
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
assert sha(archive)=="6548f65ccb84a7439a73480b808da6101e36e5211e9f35f7bcb55e92bc1d9509"
assert sha(clang)=="a50ded9e62bb90048748f46106e31bf57f3e5262c5ab93134db9d8f082e89c4b"
z=zipfile.ZipFile(archive);assert z.testzip() is None
rows=json.loads(z.read("dart-vm-regexp7-root15-38-provenance.json"))
rows=sorted([r for r in rows if r["status"]=="verified-native-and-raw" and r["raw_kind"]=="llvm-bitcode-ios-arm64-min15"],key=lambda r:r["raw_bytes"])
assert len(rows)>=3
selected=[rows[0],rows[len(rows)//2],rows[-1]]
assert len({r["target"] for r in selected})==3
results=[]
for r in selected:
 t=r["target"];raw=tmp/"raw"/t;raw.parent.mkdir(parents=True,exist_ok=True)
 raw.write_bytes(z.read("raw/"+t));assert sha(raw)==r["raw_sha256"]
 assert raw.stat().st_size==r["raw_bytes"]
 old=r["native_lower_command"]
 assert old[0].endswith("/clang") and old[1:8]==["-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir"] and old[-2]=="-o"
 expected=r["native_sha256"];actual=[]
 for i in range(2):
  dst=tmp/("native-"+str(i))/t;dst.parent.mkdir(parents=True,exist_ok=True)
  cmd=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(raw),"-o",str(dst)]
  proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
  result={"exit":proc.returncode,"command":cmd,"diagnostic":proc.stdout.decode(errors="replace")[-2000:]}
  if proc.returncode==0:
   data=dst.read_bytes();assert struct.unpack_from("<II",data)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",data,12)[0]==1
   off=32;plat=[]
   for _ in range(struct.unpack_from("<I",data,16)[0]):
    c,n=struct.unpack_from("<II",data,off)
    if c==0x32:plat.append(struct.unpack_from("<II",data,off+8))
    off+=n
   assert plat==[(2,0xf0000)]
   result.update(native_sha256=sha(dst),native_bytes=len(data),match_expected=sha(dst)==expected)
   dst.unlink()
  actual.append(result)
 results.append({"target":t,"raw_sha256":r["raw_sha256"],"raw_bytes":r["raw_bytes"],"prior_native_sha256":expected,"prior_native_bytes":r["native_bytes"],"actual_replays":actual,"both_equal_original":all(v.get("match_expected") for v in actual)})
 raw.unlink()
report.write_text(json.dumps({"artifact_id":18381356552,"artifact_sha256":sha(archive),"compiler_sha256":sha(clang),"selected_by_raw_size":"smallest/median/largest verified old VM bitcode","results":results,"all_six_native_replays_equal_original":all(r["both_equal_original"] for r in results),"no_duplicate_native_retained":True,"no_new_target_credit":True,"storage_policy_changed":False},indent=2)+"\n")
print("DETERMINISTIC_OLDER_NATIVE_REPLAY",report.read_text(),flush=True)
