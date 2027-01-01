#!/usr/bin/env python3
"""Materialize the exact relative Vulkan checkout tree declared by the older DEPS."""
import ast,concurrent.futures,pathlib,re,subprocess,sys,urllib.parse,json
src,out=map(pathlib.Path,sys.argv[1:])
parent=src/"flutter/third_party/vulkan-deps"
pin="a9e2ca3b57aba86a22a2df1b84bf12f8cc98806e"
assert subprocess.check_output(["git","-C",str(parent),"rev-parse","HEAD"],text=True).strip()==pin
def assignments(file):
    t=ast.parse(file.read_text())
    return {n.targets[0].id:n.value for n in t.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
flutter=assignments(src.parents[1]/"DEPS")
assert ast.literal_eval(flutter["recursedeps"])==["engine/src/flutter/third_party/vulkan-deps"]
a=assignments(parent/"DEPS")
assert ast.literal_eval(a["use_relative_paths"]) is True
variables=ast.literal_eval(a["vars"])
deps=ast.literal_eval(a["deps"])
assert len(deps)==10
def check(item):
    path,desc=item
    assert re.fullmatch(r"[a-z-]+/src",path),path
    assert set(desc)=={"url"},desc
    url,pin=desc["url"].format_map(variables).rsplit("@",1)
    assert urllib.parse.urlparse(url).hostname=="chromium.googlesource.com" and url.startswith("https://chromium.googlesource.com/external/github.com/") and re.fullmatch(r"[0-9a-f]{40}",pin)
    dest=parent/path
    def git(*args):subprocess.run(["git","-C",str(dest),*args],check=True,timeout=180)
    if not (dest/".git").exists():
        dest.mkdir(parents=True,exist_ok=True)
        git("init","-q")
        git("remote","add","origin",url)
        git("-c","protocol.version=2","fetch","--depth","1","--filter=blob:none","origin",pin)
        # Check out only these public upstream source repositories declared
        # by the pinned recursive DEPS; no compiler/tool invocation.
        git("checkout","--detach","FETCH_HEAD")
    actual=subprocess.check_output(["git","-C",str(dest),"rev-parse","HEAD"],text=True).strip()
    assert actual==pin,(path,actual,pin)
    print("FETCHED_EXACT_RECURSIVE_VULKAN_DEP",path,pin,flush=True)
    return {"path":path,"url":url,"pin":pin,"commit":actual}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    result=list(pool.map(check,sorted(deps.items())))
(out/"recursive-vulkan-DEPS.original").write_bytes((parent/"DEPS").read_bytes())
(out/"recursive-vulkan-pins.json").write_text(json.dumps(result,indent=2)+"\n")
