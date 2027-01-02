#!/usr/bin/env python3
"""Direct candidate delta (hybrid -> pure) and Translation ObjC metadata; read verified local Mach-O images only."""
import argparse,json
from pathlib import Path
from compare import names,internal_set,methods_diff,mtlb,nlist_defined,write
from macho import unpack
from objc import analyze

def main():
 p=argparse.ArgumentParser()
 p.add_argument('--official',type=Path,required=True);p.add_argument('--hybrid',type=Path,required=True);p.add_argument('--pure',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
 q=p.parse_args()
 a,b,c=[unpack(v) for v in (q.official,q.hybrid,q.pure)]
 assert a["sha"]=="7edde2cb037cba41063dbcb0713b7c092b06d9e4c75341ac16c8d2e728e31619"
 assert b["sha"]=="8ecca2ce00c7da4734078ae9dc56964042fcaf273402983a1d80c7687aff9025"
 assert c["sha"]=="ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9"
 q.out.mkdir(parents=True,exist_ok=True)
 # Relabel only schema keys, not symbol identifiers.
 def nm(x,y):
  z=names(x,y)
  return {"hybrid_count":z["official_count"],"pure_count":z["lab_count"],"common_count":z["common_count"],"hybrid_only":z["official_only"],"pure_only":z["lab_only"]}
 d={"inputs":{k:{x:v[x] for x in ("sha","bytes","UUID","build_version","install_name")} for k,v in (("official",a),("hybrid",b),("pure",c))}}
 d["exports"]=nm(b["exports"],c["exports"])
 d["exports"]["changed_export_flags"]={n:[b["exports"][n]["flags"],c["exports"][n]["flags"]] for n in sorted(set(b["exports"])&set(c["exports"])) if b["exports"][n]["flags"]!=c["exports"][n]["flags"]}
 for k in ("chain_imports","undefs"):
  d[k]=nm(b[k],c[k])
  d[k]["pure_only_provider"]={n:c[k][n] for n in d[k]["pure_only"]}
  d[k]["hybrid_only_provider"]={n:b[k][n] for n in d[k]["hybrid_only"]}
  d[k]["changed_provider_or_weak"]={n:[{x:y for x,y in b[k][n].items() if x!="desc"},{x:y for x,y in c[k][n].items() if x!="desc"}] for n in sorted(set(b[k])&set(c[k])) if {x:y for x,y in b[k][n].items() if x!="desc"}!={x:y for x,y in c[k][n].items() if x!="desc"}}
 d["dylibs"]=nm([x["path"] for x in b["load"]],[x["path"] for x in c["load"]])
 d["metadata_name_deltas"]={k:nm(b["strings"].get(k,[]),c["strings"].get(k,[])) for k in ("__objc_classname","__objc_methname","__objc_methtype","__swift5_reflstr","__swift5_typeref")}
 d["sections"]={k:[b["sections"].get(k),c["sections"].get(k)] for k in sorted(set(b["sections"])|set(c["sections"])) if b["sections"].get(k)!=c["sections"].get(k)}
 _,_,_,bd,bt=nlist_defined(q.hybrid);_,_,_,cd,ct=nlist_defined(q.pure)
 for k,x,y in (("defined",bd,cd),("text",bt,ct)):
  v=internal_set(x,y,True);d[k]=nm(x,y);d[k].update({"hybrid_only_names_sha256":v["official_only_names_sha256"],"pure_only_names_sha256":v["lab_only_names_sha256"],"common_names_sha256":v["common_names_sha256"]})
 d["metal_groups"]={str(k):{"hybrid_sha256":v["sha256"],"pure_sha256":mtlb(q.pure)[k]["sha256"],"exact_equal":v["sha256"]==mtlb(q.pure)[k]["sha256"]} for k,v in mtlb(q.hybrid).items()}
 write(q.out/"hybrid-to-pure.json",d)
 ac,ag,ap=analyze(q.official,a);bc,bg,bp=analyze(q.hybrid,b);cc,cg,cp=analyze(q.pure,c)
 def clean(v):
  if isinstance(v,dict):return {k:clean(x) for k,x in v.items() if k!="imp"}
  if isinstance(v,list):return [clean(x) for x in v]
  return v
 w={"scope":"Actual Objective-C metadata/type encodings and ivar layout, not source identity or runtime behavior. No implementation addresses retained.","class_counts":{"official":len(ac),"hybrid":len(bc),"pure":len(cc)}}
 for k,x,y,keys in (("classes",bc,cc,("-","+")),("categories",bg,cg,("-","+")),("protocols",bp,cp,("required_instance","required_class","optional_instance","optional_class"))):
  w[k]=methods_diff(x,y,keys);w[k]["labels"]={"official":"hybrid candidate (first input)","lab":"pure candidate (second input)"}
 w["layout_changes"]={n:{k:[bc[n][k],cc[n][k]] for k in ("instance_start","instance_size","ivars","properties") if bc[n][k]!=cc[n][k]} for n in sorted(set(bc)&set(cc)) if any(bc[n][k]!=cc[n][k] for k in ("instance_start","instance_size","ivars","properties"))}
 targets=sorted({n for n in set(ac)|set(bc)|set(cc) if "Translat" in n or n in set(cc)-set(bc)})
 w["translation_class_inventories"]={n:{k:clean(g.get(n)) for k,g in (("official",ac),("hybrid",bc),("pure",cc))} for n in targets}
 write(q.out/"hybrid-to-pure-objc.json",w)
 print("DIRECT_OK",d["chain_imports"]["hybrid_count"],d["chain_imports"]["pure_count"],d["chain_imports"]["common_count"],"objc",w["class_counts"],targets)
if __name__=="__main__":main()
