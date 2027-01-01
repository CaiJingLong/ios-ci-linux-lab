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
 "flutter/third_party/skia":("8df24be66531469e576a806749a0202ae26b8d08",["include","src","modules","third_party"]),
 "flutter/third_party/harfbuzz":("49844c32a7a3f6be371355a1213c952a3f4a44e7",["src"]),
 "flutter/third_party/icu":("d578f2e8b7bd5938e21cfb6bf15c079e0aa5b738",["source/common","source/i18n"]),
 "flutter/third_party/expat":("8e49998f003d693213b538ef765814c7d21abada",["expat/lib"]),
 "flutter/third_party/libjpeg-turbo/src":("0fb821f3b2e570b2783a94ccd9a2fb1f4916ae9f",[]),
 "flutter/third_party/libpng":("ced6b6c0c1e24716423a417b399d3c7d4623890d",[]),
 "flutter/third_party/libwebp":("ca332209cb5567c9b249c86788cb2dbf8847e760",["src"]),
 "flutter/third_party/wuffs":("600cd96cf47788ee3a74b40a6028b035c9fd6a61",["release/c"]),
 "flutter/third_party/zlib":("7eda07b1e067ef3fd7eea0419c88b5af45c9a776",[]),
}
critical={"flutter/third_party/libcxx","flutter/third_party/libcxxabi","flutter/third_party/skia"}
allowed=set(ast.literal_eval(a["allowed_hosts"]))
def fetch(item):
 path,(pin,sparse)=item
 url,actual_pin=deps["engine/src/"+path].rsplit("@",1)
 assert url.startswith("https://") and urllib.parse.urlparse(url).hostname in allowed and actual_pin==pin and re.fullmatch(r"[0-9a-f]{40}",pin)
 dest=src/path;dest.mkdir(parents=True,exist_ok=True)
 def git(*args):subprocess.run(["git","-C",str(dest),*args],check=True,timeout=180)
 git("init","-q");git("remote","add","origin",url)
 actual_url=url
 try:git("-c","protocol.version=2","fetch","--depth","1","--filter=blob:none","origin",pin)
 except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
    if path!="flutter/third_party/wuffs":raise
    # Exact same public pinned object on the previously verified source mirror.
    actual_url="https://github.com/google/wuffs-mirror-release-c.git"
    git("-c","protocol.version=2","fetch","--depth","1",actual_url,pin)
 if sparse:
    git("sparse-checkout","init","--cone");git("sparse-checkout","set",*sparse)
 git("checkout","--detach","FETCH_HEAD")
 objtype=subprocess.check_output(["git","-C",str(dest),"cat-file","-t",pin],text=True).strip()
 assert objtype in ("commit","tag")
 peeled=subprocess.check_output(["git","-C",str(dest),"rev-parse",pin+"^{commit}"],text=True).strip()
 actual=subprocess.check_output(["git","-C",str(dest),"rev-parse","HEAD"],text=True).strip()
 assert actual==peeled
 print("EXACT_SKIA_DEP",path,pin,objtype,actual,flush=True)
 return {"path":path,"url":url,"actual_url":actual_url,"pin":pin,"pin_type":objtype,"actual_commit":actual,"sparse_paths":sparse,"status":"verified"}
def safe_fetch(item):
 try:return fetch(item)
 except (subprocess.CalledProcessError,subprocess.TimeoutExpired,AssertionError) as e:
    if item[0] in critical:raise
    print("PINNED_DEP_UNAVAILABLE",item[0],repr(e),flush=True)
    return {"path":item[0],"pin":item[1][0],"status":"unavailable","error":repr(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(safe_fetch,sorted(wanted.items())))
(out/"dependency-pins.json").write_text(json.dumps(r,indent=2)+"\n")
