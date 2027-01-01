#!/usr/bin/env python3
"""Deterministically pack only this new experiment's physical raw+native payloads; verify before local cleanup."""
import pathlib,sys,hashlib,json,tarfile,tempfile,subprocess,shutil,time
out=pathlib.Path(sys.argv[1]);prefix=sys.argv[2]
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
    while chunk:=f.read(1024*1024):h.update(chunk)
 return h.hexdigest()
provpath=out/(prefix+"-provenance.json");summarypath=out/(prefix+"-summary.json")
rows=json.loads(provpath.read_text());summary=json.loads(summarypath.read_text())
targets={r["target"]:r for r in rows}
paths=[]
# Native-only is explicit and accepted ONLY where deterministic raw regeneration matches.
# Include all actually retained raw/native files, including withheld
# diagnostic candidates. Only verified-native-and-raw rows count.
for r in sorted(rows,key=lambda x:x["target"]):
 for kind in ("raw","native"):
  name=kind+"/"+r["target"];p=out/name
  if not p.is_file():continue
  assert not p.is_symlink() and sha(p)==r[kind+"_sha256"] and p.stat().st_size==r[kind+"_bytes"],name
  paths.append((name,p,r[kind+"_sha256"],r[kind+"_bytes"],r["status"]))
for kind in ("raw","native"):
 physical={str(p.relative_to(out)) for p in (out/kind).rglob("*.o")}
 assert physical=={n for n,_,_,_,_ in paths if n.startswith(kind+"/")},kind
assert all((out/"raw"/r["target"]).is_file() and (out/"native"/r["target"]).is_file() for r in rows if r["status"]=="verified-native-and-raw")
assert all(not (out/"raw"/r["target"]).exists() and (out/"native"/r["target"]).is_file() and r["raw_regeneration_match"] and r["raw_sha256"]==r["raw_regenerated_sha256"] and r["raw_bytes"]==r["raw_regenerated_bytes"] and r["raw_retained"] is False and r["raw_lto_link_verified"] is False for r in rows if r["status"]=="verified-native-only-raw-regeneration-match")
if not paths:
 print("No retained physical payloads to pack")
 sys.exit(0)
start=time.monotonic()
assert shutil.which("zstd"),"zstd compressor unavailable; uncompressed payloads remain physically retained"
container=out/"verified-payloads.tar.zst"
with tempfile.TemporaryDirectory(prefix="older-payload-packing-") as td:
 work=pathlib.Path(td);tar=work/"payloads.tar";roundtrip=work/"roundtrip.tar"
 with tarfile.open(tar,"w",format=tarfile.PAX_FORMAT) as t:
  for name,p,_,n,_ in paths:
   ti=tarfile.TarInfo(name);ti.size=n;ti.mtime=0;ti.uid=ti.gid=0;ti.uname=ti.gname="";ti.mode=0o644
   with p.open("rb") as data:t.addfile(ti,data)
 tarsha=sha(tar)
 subprocess.run(["zstd","-q","-19","-T2","--check","-f",str(tar),"-o",str(container)],check=True,timeout=240)
 assert container.is_file()
 subprocess.run(["zstd","-q","-d","-f",str(container),"-o",str(roundtrip)],check=True,timeout=120)
 assert sha(roundtrip)==tarsha and roundtrip.stat().st_size==tar.stat().st_size
 with tarfile.open(roundtrip,"r:") as t:
  members=t.getmembers();assert [m.name for m in members]==[n for n,*_ in paths] and all(m.isfile() for m in members)
  for name,p,expected,n,_ in paths:
   m=t.getmember(name);assert m.size==n and hashlib.sha256(t.extractfile(m).read()).hexdigest()==expected
 summary.update(payload_layout="tar.zst",packed_payload_container=container.name,packed_payload_sha256=sha(container),packed_payload_bytes=container.stat().st_size,inner_tar_sha256=tarsha,inner_tar_bytes=tar.stat().st_size,pack_level=19,zstd_version=subprocess.check_output(["zstd","--version"],text=True).strip(),packed_members=len(paths),packed_accepted_members=sum(status in ("verified-native-and-raw","verified-native-only-raw-regeneration-match") for *_,status in paths),packed_native_only_members=sum(status=="verified-native-only-raw-regeneration-match" for *_,status in paths),packed_withheld_members=sum(status not in ("verified-native-and-raw","verified-native-only-raw-regeneration-match") for *_,status in paths),all_inner_members_roundtrip_verified=True)
 for r in rows:
  retained=[k for k in ("raw","native") if (out/k/r["target"]).is_file()]
  if retained:r.update(payload_layout="tar.zst",payload_container=container.name,retained_payload_kinds=retained)
 # Atomic replacements of only new local metadata after packing is fully
 # validated; no prior GitHub artifact changed or removed.
 provpath.write_text(json.dumps(rows,indent=2)+"\n")
 summary["packing_seconds"]=round(time.monotonic()-start,3)
 summarypath.write_text(json.dumps(summary,indent=2)+"\n")
 (out/"packed-payload-receipt.json").write_text(json.dumps({"container":container.name,"container_sha256":sha(container),"tar_sha256":tarsha,"members":[{"path":n,"sha256":h,"bytes":s,"status":st} for n,_,h,s,st in paths],"all_inner_members_verified":True,"prior_artifacts_modified":False},indent=2)+"\n")
# New staging copies alone are redundant after exact packed roundtrip.
for kind in ("raw","native"):
 if (out/kind).exists():shutil.rmtree(out/kind)
assert container.is_file() and sha(container)==summary["packed_payload_sha256"]
print("NEW_BOUNDED_LOSSLESS_PAYLOAD_PACKED",json.dumps({k:v for k,v in summary.items() if k.startswith(("packed","payload_layout","inner_tar","packing","zstd","all_inner"))}),flush=True)
