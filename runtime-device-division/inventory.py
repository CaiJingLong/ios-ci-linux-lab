import hashlib, io, json, os, pathlib, re, subprocess, sys, tarfile, zipfile
nm, root, out = sys.argv[1:]
root, out = pathlib.Path(root), pathlib.Path(out)
manifest=json.loads((root/"runtime-device-division/input-manifest.json").read_text())
results=[]
runtime_symbols={"___udivti3","___umodti3","___udivmodti4"}
for a in manifest:
    p=pathlib.Path(a["stage"]+".zip")
    subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2","--max-time","180","-H","@-",f"https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{a['artifact_id']}/zip","-o",str(p)],input=("Authorization: Bearer "+os.environ["GH_TOKEN"]+"\n").encode(),check=True)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==a["zip_sha256"],a
    objects=[]; files=[]; paths=[]
    tmp=pathlib.Path(a["stage"]); tmp.mkdir()
    def scan(name, data, depth=0):
        assert depth<4
        if name.endswith((".o",".a")):
            path=tmp/f"{len(objects):04d}{pathlib.Path(name).suffix}"
            path.write_bytes(data); objects.append(str(path)); paths.append(name)
        elif name.endswith((".tar.gz",".tgz",".tar")):
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as t:
                for item in t:
                    if item.isfile(): scan(name+"!"+item.name,t.extractfile(item).read(),depth+1)
        elif name.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for item in z.infolist():
                    if not item.is_dir(): scan(name+"!"+item.filename,z.read(item),depth+1)
        elif name.endswith("manifest.json"):
            files.append(name)
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        for item in z.infolist():
            if not item.is_dir(): scan(item.filename,z.read(item))
    assert objects
    # Print all defined external symbols including weak; this can distinguish
    # template instantiations from actual lib source by member source paths.
    defined=set(); undefined=set(); hits={}
    for i in range(0,len(objects),64):
        group=objects[i:i+64]
        d=subprocess.check_output([nm,"--defined-only","--extern-only",*group],text=True)
        u=subprocess.check_output([nm,"--undefined-only",*group],text=True)
        defined.update(line.split()[-1] for line in d.splitlines() if re.match(r"^\s*[0-9a-fA-F]+\s+\w\s+",line))
        undefined.update(line.split()[-1] for line in u.splitlines() if re.match(r"^\s*U\s+",line))
    actual_runtime_sources=[p for p in paths if re.search(r"(^|[/!])(?:libcxx(?:abi)?|llvm_libc|compiler[-_]rt)(?:[/!.]|$)",p,re.I)]
    result={"artifact_id":a["artifact_id"],"producer_head":a["producer_head"],"zip_sha256":a["zip_sha256"],"zip_member_names":names,"object_paths":paths,"source_manifests":files,"actual_runtime_source_paths":actual_runtime_sources,"matching_compiler_rt_definitions":sorted(runtime_symbols&defined),"matching_compiler_rt_imports":sorted(runtime_symbols&undefined),"defined_flutter_namespace_count":sum("__fl" in s for s in defined),"undefined_flutter_namespace_count":sum("__fl" in s for s in undefined)}
    results.append(result)
    print(json.dumps({k:v for k,v in result.items() if k not in ("object_paths","zip_member_names")},indent=2))
(out/"existing-runtime-inventory.json").write_text(json.dumps(results,indent=2)+"\n")
# Refuse duplicate producer objects. If a genuine runtime is already available,
# the next step must reuse that archive rather than compile the same runtime.
assert not (runtime_symbols & {s for r in results for s in r["matching_compiler_rt_definitions"]}),"compiler-rt already present; reuse required"
