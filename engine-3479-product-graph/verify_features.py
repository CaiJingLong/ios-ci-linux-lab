#!/usr/bin/env python3
import sys,re,json,pathlib
p,out=map(pathlib.Path,sys.argv[1:]);s=p.read_text()
# The exact IR FeaturesString function must pass the literal "product" to the
# real AddString call, rather than infer mode from a global string inventory.
m=re.search(r'^define[^\n]*@_ZN4dart4Dart14FeaturesStringEPNS_12IsolateGroupENS_8Snapshot4KindE\([^\n]*\n(.*?)^}',s,re.M|re.S);assert m,"missing actual FeaturesString definition"
calls=[x for x in m.group(1).splitlines() if "BaseTextBuffer9AddStringEPKc" in x];assert calls
line=calls[0];names=re.findall(r'@([A-Za-z_.0-9]+)',line)
product=[n for n in names if re.search(r'^@'+re.escape(n)+r'\s*=.*c"product\\00"',s,re.M)]
assert len(product)==1,(line,names)
out.write_text(json.dumps({"actual_features_string": "product", "first_AddString_call":line.strip(),"product_literal_global":product[0],"target":re.search(r'^target triple = "(.*?)"',s,re.M).group(1),"no_link_or_device_runtime":True},indent=2)+"\n")
print("ACTUAL_PRODUCT_FEATURE_STRING",line.strip())
