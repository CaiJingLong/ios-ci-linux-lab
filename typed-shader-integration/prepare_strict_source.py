#!/usr/bin/env python3
"""Generate a strict-link SOURCE ONLY after exact three new embed ZIPs exist.
No runner dispatch, no link, no mutation of the original strict script.
"""
import hashlib,json,pathlib,re,sys
from mtlb_gate import BASE,ENGINE,blob_sha,read_zip,require,sha,parse_group
BASE_BLOB="7914abf18d8b1ba1cadad94b4f3a4dfa387c2b9a"
def prep(original,zipdir,pins,output):
 source=original.read_bytes();require(blob_sha(source)==BASE_BLOB,"not exact corrected hybrid strict source")
 pins=json.loads(pins.read_text());require(set(pins)==set(BASE),"all three new shader embed proofs required")
 values={};common_admission=set();unique=set()
 for group in BASE:
  aid,digest,size,stem,count,oldsha=BASE[group]
  q=pins[group]
  require(set(q)=={"id","sha256","bytes","run","head","admission_sha256"},"pin schema")
  require(type(q["id"]) is int and q["id"] not in {p[0] for p in BASE.values()} and q["id"] not in unique,"old/repeated embed artifact")
  require(type(q["run"]) is int and q["run"]>0 and re.fullmatch("[0-9a-f]{40}",q["head"]),"bad pinned workflow receipt")
  require(re.fullmatch("[0-9a-f]{64}",q["admission_sha256"]),"not pinned admission")
  unique.add(q["id"]);common_admission.add(q["admission_sha256"])
  with read_zip(zipdir/f'{q["id"]}.zip',q["sha256"],q["bytes"]) as z:
   m=json.loads(z.read("manifest.json"))
   ad=z.read("shader-integration-admission.json")
   receipt=json.loads(ad)
   require(sha(ad)==q["admission_sha256"] and receipt["status"]=="all-64-verified-candidate-admission" and receipt["engine"]==ENGINE and not receipt["production_runtime_acceptance"] and not receipt["actual_gpu_verified"],"wrong or incomplete admission")
   require(m["engine"]==ENGINE and m["prior_embed_artifact"]==aid and m["updated_shader_abi_admission_sha256"]==q["admission_sha256"],"wrong prior target or gate")
   require(m["canonical_credit"]==0 and not m["canonical_original_candidate"] and m["generated_profile_distinct"],"incorrect canonical scope")
   require(m["compile_exit"]==m["lower_exit"]==0 and m["native_sha256"]==sha(z.read(m["native_path"])) and m["original_sha256"]==sha(z.read(m["original_path"])),"embed object bytes")
   b=z.read(f"generated/{stem}.metallib")
   require(sha(b)==m["payload_sha256"] and len(b)==m["length_value"]==m["payload_bytes"] and sha(b)!=oldsha,"new payload size/hash")
   require(b==z.read(f"native-readback-{stem}.metallib")==z.read(f"raw-readback-{stem}.metallib"),"native/raw actual payload readback")
   r=parse_group(b);require(len(r)==len(m["payload_entries"])==count and [x.name for x in r]==[x["entry"] for x in m["payload_entries"]],"payload entries")
   values[group]=[q["id"],q["sha256"],q["bytes"],q["run"],q["head"],stem,m["target"],m["native_sha256"],m["original_sha256"],m["payload_sha256"],m["payload_bytes"],count]
 require(len(common_admission)==1,"mixed admission receipts")
 s=source.decode()
 for group,v in values.items():
  oldaid=BASE[group][0]
  pattern=r"(?m)^add_shader_payload\("+str(oldaid)+r",.*\)$"
  line="add_shader_payload("+",".join(json.dumps(x,separators=(",",":")) for x in v)+")"
  s,n=re.subn(pattern,lambda _:line,s);require(n==1,"wrong baseline shader call site")
 marker='        assert m["target"]==t and m["canonical_credit"]==m["canonical_new_target_count"]==0 and not m["canonical_original_candidate"]'
 addition=marker+f'\n        assert m["updated_shader_abi_admission_sha256"]=="{next(iter(common_admission))}"'
 require(s.count(marker)==1,"old strict admission anchor mismatch")
 s=s.replace(marker,addition)
 require(not output.exists(),"will not overwrite existing strict source")
 compile(s,str(output),"exec")
 output.write_text(s)
 print("Prepared immutable corrected strict source with exactly three embed-call substitutions and one added admission check; no link dispatched.")
if __name__=="__main__":
 require(len(sys.argv)==5,"prepare_strict_source.py BASE_STRICT ZIP_DIR PINS.json NEW_STRICT")
 prep(*map(pathlib.Path,sys.argv[1:]))
