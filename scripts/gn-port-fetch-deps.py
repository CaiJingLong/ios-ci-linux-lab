#!/usr/bin/env python3
"""Resolve missing GN dependency repos from pinned Flutter DEPS without executing it."""
import ast, pathlib, re, shlex, subprocess, sys, urllib.parse
root=pathlib.Path(sys.argv[1]).resolve()
log_path=pathlib.Path(sys.argv[2])
depsfile=pathlib.Path(sys.argv[3])
tree=ast.parse(depsfile.read_text())
assign={n.targets[0].id:n.value for n in tree.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
values={}
for k,v in zip(assign["vars"].keys,assign["vars"].values):
    if isinstance(k,ast.Constant) and isinstance(v,ast.Constant):
        values[k.value]=v.value
def evaluate(node):
    if isinstance(node,ast.Constant): return node.value
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add): return evaluate(node.left)+evaluate(node.right)
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=="Var" and len(node.args)==1:
        return values[evaluate(node.args[0])]
    raise ValueError(ast.dump(node))
allowed=set(ast.literal_eval(assign["allowed_hosts"]))
repos={}
for k,v in zip(assign["deps"].keys,assign["deps"].values):
    try:
        p=evaluate(k)
        if not p.startswith("engine/src/"): continue
        uri=evaluate(v) if not isinstance(v,ast.Dict) else evaluate(next(x for a,x in zip(v.keys,v.values) if isinstance(a,ast.Constant) and a.value=="url"))
        if not isinstance(uri,str): continue
        url,rev=uri.rsplit("@",1)
        if not (url.startswith("https://") and urllib.parse.urlparse(url).hostname in allowed and re.fullmatch("[0-9a-f]{40}",rev)): continue
        repos[p.removeprefix("engine/src/")]=(url,rev)
    except (ValueError,KeyError,StopIteration,TypeError): continue
log=log_path.read_text()
if len(sys.argv)>4 and sys.argv[4]=="--scan-include-dirs":
    base=root/"out/ios_release"
    missing_roots=set()
    for line in log.splitlines():
        try: args=shlex.split(line)
        except ValueError: continue
        for i,arg in enumerate(args):
            if arg in ("-I","-isystem","-iquote","-F") and i+1<len(args): dep=args[i+1]
            elif arg.startswith("-I") and len(arg)>2: dep=arg[2:]
            elif arg.startswith("-isystem") and len(arg)>8: dep=arg[8:]
            else: continue
            candidate=(base/dep).resolve()
            try: rel=str(candidate.relative_to(root))
            except ValueError: continue
            if candidate.exists(): continue
            matches=[k for k in repos if rel==k or rel.startswith(k+"/")]
            if matches: missing_roots.add(max(matches,key=len))
    for name in sorted(missing_roots):
        if (root/name/".git").exists(): continue
        print("Missing actual Ninja compiler include root",name,flush=True)
        subprocess.run([sys.executable,__file__,str(root),str(log_path),str(depsfile),"--include-root",name],check=True,timeout=240)
    sys.exit(0)
missing=re.findall(r"Unable to load:\s*\n\s*([^\n]+)",log)
ninja_mode=not missing
if len(sys.argv)>5 and sys.argv[4]=="--include-root":
    # Only pinned roots present in the actual command list scan.
    name=sys.argv[5]
    assert name in repos
    p=root/name/"include"
    ninja_mode=True
elif not missing:
    # Ninja dry-run fails before compilation when a tracked source file was
    # not part of the initial GN dependency graph discovery.
    ninja=re.search(r"ninja: error: '([^']+)', needed by .*missing and no known rule",log)
    if not ninja:
        print("No missing GN or Ninja source input repo to resolve.")
        sys.exit(2)
    p=(root/"out/ios_release"/ninja.group(1)).resolve()
else:
    p=pathlib.Path(missing[0].strip())
try: rel=str(p.relative_to(root))
except ValueError: sys.exit(2)
matches=[k for k in repos if rel.startswith(k+"/")]
if not matches:
    print("No pinned git DEPS entry for",rel)
    sys.exit(2)
path=max(matches,key=len)
url,rev=repos[path]
dest=root/path
if (dest/".git").exists():
    # Fetch any tracked missing file omitted by our initial sparse filter;
    # never manufacture a missing generated file.
    subpath=rel[len(path)+1:]
    actual=subprocess.check_output(["git","-C",str(dest),"rev-parse","HEAD"],text=True).strip()
    pinned=subprocess.check_output(["git","-C",str(dest),"rev-parse",f"{rev}^{{commit}}"],text=True).strip()
    if actual != pinned: sys.exit(2)
    tracked=subprocess.run(["git","-C",str(dest),"cat-file","-e",f"HEAD:{subpath}"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if tracked.returncode==0 and "/" in subpath:
        subtree=subpath.rsplit("/",1)[0]
        if ninja_mode:
            subprocess.run(["git","-C",str(dest),"sparse-checkout","disable"],check=True,timeout=180)
        else:
            subprocess.run(["git","-C",str(dest),"sparse-checkout","add",subtree],check=True,timeout=180)
        if (dest/subpath).exists():
            print("FETCHED_TRACKED_SPARSE_PATH",path,subpath,flush=True)
            sys.exit(0)
    print("Repo already fetched but file is missing:",path)
    sys.exit(2)
print("Fetching exact pinned source",path,url,rev,flush=True)
dest.mkdir(parents=True,exist_ok=True)
def git(*args): subprocess.run(["git","-C",str(dest),*args],check=True,timeout=180)
git("init","-q")
git("remote","add","origin",url)
git("-c","protocol.version=2","fetch","--depth","1","--filter=blob:none","origin",rev)
# GN configuration needs all tracked build files, source and public headers.
# Sparse checkout the first-level missing path plus known source directories.
subdirs=set(["build","gn","include","src","source","runtime","tools","absl","third_party","flutter","utils","pkg","sdk","modules"])
part=rel[len(path)+1:].split("/",1)[0]
if "/" in rel[len(path)+1:]: subdirs.add(part)
git("sparse-checkout","init","--cone")
git("sparse-checkout","set",*sorted(subdirs))
git("checkout","--detach","FETCH_HEAD")
if ninja_mode:
    git("sparse-checkout","disable")
actual=subprocess.check_output(["git","-C",str(dest),"rev-parse","HEAD"],text=True).strip()
pinned=subprocess.check_output(["git","-C",str(dest),"rev-parse",f"{rev}^{{commit}}"],text=True).strip()
assert actual==pinned
print("FETCHED_PINNED_DEP",path,"object",rev,"commit",actual,flush=True)
