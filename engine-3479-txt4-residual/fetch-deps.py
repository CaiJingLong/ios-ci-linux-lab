import pathlib,sys,ast,subprocess,concurrent.futures,re,urllib.parse,json
checkout,out=map(pathlib.Path,sys.argv[1:]);src=checkout/"engine/src"
t=ast.parse((checkout/"DEPS").read_text())
a={n.targets[0].id:n.value for n in t.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
vars={k.value:v.value for k,v in zip(a["vars"].keys,a["vars"].values) if isinstance(k,ast.Constant) and isinstance(v,ast.Constant)}
def expr(n):
 if isinstance(n,ast.Constant):return n.value
 if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Add):return expr(n.left)+expr(n.right)
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="Var" and len(n.args)==1:return vars[expr(n.args[0])]
 raise ValueError(ast.dump(n))
deps={}
for k,v in zip(a["deps"].keys,a["deps"].values):
 try:
    path=expr(k)
    val=expr(v) if not isinstance(v,ast.Dict) else expr(next(x for key,x in zip(v.keys,v.values) if isinstance(key,ast.Constant) and key.value=="url"))
    if isinstance(val,str):deps[path]=val
 except (ValueError,KeyError,TypeError,StopIteration):pass
wanted={
 "flutter/third_party/libcxx":("bd557f6f764d1e40b62528a13b124ce740624f8f",["include"]),
 "flutter/third_party/libcxxabi":("a4dda1589d37a7e4b4f7a81ebad01b1083f2e726",["include"]),
 "flutter/third_party/icu":("d578f2e8b7bd5938e21cfb6bf15c079e0aa5b738",["source/common","source/i18n"]),
 "flutter/third_party/dart":("416e33b0ffaef062a60ec966bb8c82ed2b83f128",["runtime/include"]),
 "flutter/third_party/flatbuffers":("067bfdbde9b10c1beb5d6b02d67ae9db8b96f736",["include"]),
 "flutter/third_party/skia":("8df24be66531469e576a806749a0202ae26b8d08",["include","src","modules","third_party"]),
 "flutter/third_party/boringssl/src":("c7eb007fd10627f1abb41a3e368b85e24cd20af9",["include"]),
 "flutter/third_party/googletest":("e9907112b47255d50b4d343e7e2160bce8dc85d1",["googletest/include"]),
 "flutter/third_party/harfbuzz":("49844c32a7a3f6be371355a1213c952a3f4a44e7",["src"]),
 "flutter/third_party/rapidjson":("47253cab97e9cfe99dbd6b90836fc11589d7d802",["include"]),
 "third_party/abseil-cpp":("564023aa53767b5f60b3a556f0a025b7b7e8241e",["absl"]),
}
allowed=set(ast.literal_eval(a["allowed_hosts"]))
def fetch(item):
 path,(pin,sparse)=item
 url,actual_pin=deps["engine/src/"+path].rsplit("@",1)
 assert url.startswith("https://") and urllib.parse.urlparse(url).hostname in allowed and actual_pin==pin and re.fullmatch(r"[0-9a-f]{40}",pin)
 dest=src/path;dest.mkdir(parents=True,exist_ok=True)
 def git(*args):subprocess.run(["git","-C",str(dest),*args],check=True,timeout=180)
 git("init","-q");git("remote","add","origin",url)
 git("-c","protocol.version=2","fetch","--depth","1","--filter=blob:none","origin",pin)
 git("sparse-checkout","init","--cone");git("sparse-checkout","set",*sparse);git("checkout","--detach","FETCH_HEAD")
 actual=subprocess.check_output(["git","-C",str(dest),"rev-parse","HEAD"],text=True).strip()
 kind=subprocess.check_output(["git","-C",str(dest),"cat-file","-t",pin],text=True).strip()
 assert kind in ("commit","tag")
 peeled=subprocess.check_output(["git","-C",str(dest),"rev-parse",pin+"^{commit}"],text=True).strip()
 assert actual==peeled
 if kind=="tag":(out/(path.rsplit("/",1)[-1]+"-pinned-tag.txt")).write_text(subprocess.check_output(["git","-C",str(dest),"cat-file","-p",pin],text=True))
 print("EXACT_FLOW_TXT_DEP",path,pin,kind,peeled,flush=True)
 return {"path":path,"url":url,"pin":pin,"pin_type":kind,"resolved_commit":peeled,"sparse_paths":sparse}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(fetch,sorted(wanted.items())))
(out/"dependency-pins.json").write_text(json.dumps(r,indent=2)+"\n")
