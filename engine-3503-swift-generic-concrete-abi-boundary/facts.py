#!/usr/bin/env python3
import hashlib,json,pathlib,re,sys
w,out=map(pathlib.Path,sys.argv[1:])
def sha(b):return hashlib.sha256(b).hexdigest()
def find(ir,needle,kind):
 pattern=r'^'+kind+r'\b[^\n]*?swiftcc\s+(.*?)\s+@"?(\$s[^"\s(]*'+needle+r'[^"\s(]*)"?\('
 m=re.search(pattern,ir,re.M);assert m,(needle,kind)
 l=ir[m.start():ir.index("\n",m.start())]
 pos=m.end();depth=1;last=pos;params=[]
 while pos<len(ir):
  c=ir[pos]
  if c in "([{<":depth+=1
  elif c in ")]}>":
   depth-=1
   if depth==0:
    if ir[last:pos].strip():params.append(ir[last:pos].strip())
    break
  elif c=="," and depth==1:params.append(ir[last:pos].strip());last=pos+1
  pos+=1
 assert depth==0,l
 def plain_type(x):
  # Normalize the calling ABI, not parameter naming or optimization attributes.
  q=re.search(r"\{[^}]*\}|<[^>]*>|\[[^\]]*\]|\b(?:ptr|void|i\d+|half|float|double)\b|%[^ ,()]+",x)
  assert q,x
  t=q.group()
  if t.startswith(("{","<","[")):return tuple(re.findall(r"\b(?:ptr|i\d+|half|float|double)\b",t))
  if t.startswith("%"):return "named_type"
  return t
 return {"symbol":m.group(2),"return":plain_type(m.group(1)),"parameters":[plain_type(x) for x in params],"structure_return_argument_indices":[i for i,x in enumerate(params) if re.search(r"\bsret\b",x)],"own_compiler_signature_line":l}
ir={p:(w/(p+".ll")).read_text() for p in ("provider","reference","defrozen")}
apis=["frozenUse","frozenCopy","resilientUse","resilientCopy","genericConcrete","genericResilient","genericAll"]
r={}
def normalized(x):return (x["return"],x["parameters"],x["structure_return_argument_indices"])
for a in apis:
 d={p:find(ir[p],a,"define" if p=="provider" else "declare") for p in ir}
 assert len({v["symbol"] for v in d.values()})==1,(a,d)
 d["correct_matches_actual_provider"]=normalized(d["provider"])==normalized(d["reference"])
 d["defrozen_matches_actual_provider"]=normalized(d["provider"])==normalized(d["defrozen"])
 r[a]=d
write=lambda name,obj:(out/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
result={"scope":"Self-owned synthetic Linux Swift source/actual compiler and genuine provider; no Apple framework, source, SDK; no Flutter object generated","swift_version":(out/"swift-version.txt").read_text(),"provider_and_both_clients_linked":True,"exact_client_executed":True,"mismatched_client_executed":False,"exact_execution_output":(out/"reference-execution.log").read_text().strip(),"measured_apis":r,"actual_object_sha256":{p:sha((w/(p+".o")).read_bytes()) for p in ("reference","defrozen")},"provider_sha256":sha((w/"provider/libLabForwarding.so").read_bytes()),"undefined_symbols_sha256":{p:sha((out/(p+"-undefined.txt")).read_bytes()) for p in ("reference","defrozen")}}
write("facts.json",result)
assert all(x["correct_matches_actual_provider"] for x in r.values())
assert all(not r[x]["defrozen_matches_actual_provider"] for x in ("frozenUse","frozenCopy","genericConcrete")),r
assert all(r[x]["defrozen_matches_actual_provider"] for x in ("resilientUse","resilientCopy","genericResilient","genericAll")),r
assert len(r["frozenUse"]["provider"]["parameters"])>len(r["frozenUse"]["defrozen"]["parameters"])
assert r["frozenCopy"]["provider"]["return"]!="void" and r["frozenCopy"]["defrozen"]["return"]=="void" and r["frozenCopy"]["defrozen"]["structure_return_argument_indices"]
print("ACTUAL_GENERIC_SUBJECT_CONCRETE_FROZEN_CALL_ABI_MISMATCH; REAL_GENERIC_VALUE_AND_RESILIENT_ABI_UNCHANGED; NEGATIVE NEVER EXECUTED")
