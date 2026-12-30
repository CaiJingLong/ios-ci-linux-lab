"""No code generation. Compare original and last-stage preprocessor inputs."""
import collections, concurrent.futures, difflib, hashlib, json, os, pathlib, re, shlex, subprocess, sys
build,tools,out,root,sdk,temp=map(pathlib.Path,sys.argv[1:7])
build=build.resolve();tools=tools.resolve();out=out.resolve();src=build.parent.parent/"flutter/third_party"
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
producers={n:temp/("p"+str(n)) for n in (49,19,3)}
records={}
groups={}
for count,base in producers.items():
    rows=[r for r in json.loads((base/"runtime-object-manifest.json").read_text()) if "native_sha256" in r]
    assert len(rows)==count
    groups[count]=[r["target"] for r in rows]
    for r in rows:
        t=r["target"]; assert t not in records
        name=pathlib.Path(t).name
        for kind,key in [("native","native_sha256"),("original","original_sha256")]:
            assert digest(base/kind/name)==r[key],(t,kind)
        records[t]=r
    for file in ("public-headers.patch","metal-public-headers.patch","libcxx.__config_site","libcxx.BUILD.gn","libcxxabi.BUILD.gn"):
        assert digest(base/file)==digest(out/file),(count,file)
assert len(records)==71
assert set(records)==set((out/"runtime-device-targets.txt").read_text().splitlines())
print("AUDIT_VERIFIED_71_PRODUCER_NATIVE_ORIGINAL_HASHES_AND_BASE_PATCHES",flush=True)
def canonical(args):
    # Every producer used the same actual GN path layout under a different
    # RUNNER_TEMP work-root. Normalize only that exact absolute root.
    tool=args[0]
    assert "/source/engine/src/" in tool, tool
    prefix=tool.split("/source/engine/src/",1)[0]
    return [s.replace(prefix,"<WORK>") for s in args]
commands={}
for t,row in records.items():
    dest=(build/t).resolve()
    lines=subprocess.check_output(["ninja","-C",str(build),"-t","commands",t],text=True).splitlines()
    candidates=[]
    for line in lines:
        args=shlex.split(line)
        if not args or "-o" not in args or "-c" not in args: continue
        if pathlib.Path(args[0]).absolute() not in (tools/"clang",tools/"clang++"): continue
        if (build/args[args.index("-o")+1]).resolve()!=dest: continue
        source=(build/args[args.index("-c")+1]).resolve()
        assert any(source.is_relative_to(src/x/"src") for x in ("libcxx","libcxxabi"))
        candidates.append((args,source))
    assert len(candidates)==1,(t,len(candidates))
    args,source=candidates[0]
    assert canonical(args)==canonical(row["command"]), (t,canonical(args),canonical(row["command"]))
    assert digest(source)==row["source_sha256"],t
    commands[t]=args
print("AUDIT_EXACT_71_GN_COMMAND_VECTORS_AND_SOURCE_HASHES_MATCH",flush=True)
scratch=temp/"libcxx-profile-preprocessed";scratch.mkdir()
marker=re.compile(r'^#\s+\d+\s+"([^"]+)"(?:\s+.*)?$')
def preprocess(t,phase):
    old=commands[t]; argv=[old[0]]
    i=1
    while i<len(old):
        v=old[i];i+=1
        if v in ("-MMD","-MD","-MP","-c"): continue
        if v in ("-MF","-MT","-MQ","-o"):
            i+=1;continue
        argv.append(v)
    # -E is the only action; -MD includes system headers in dependency file.
    # Keep warning flags, compiler choice, target and every other GN flag.
    name=pathlib.Path(t).name
    ii=scratch/(phase+"-"+name+".ii")
    dep=scratch/(phase+"-"+name+".d")
    argv+=["-E","-MD","-MF",str(dep),"-o",str(ii)]
    r=subprocess.run(argv,cwd=build,capture_output=True,text=True,timeout=180)
    if r.returncode:
        return {"error":r.stdout+r.stderr,"exit":r.returncode}
    text=ii.read_text()
    flat=[]; by_file=collections.defaultdict(list); current="<unknown>"
    for line in text.splitlines():
        m=marker.match(line)
        if m:
            current=m.group(1)
        else:
            flat.append(line)
            by_file[current].append(line)
    # Preserve the exact flattened output without preprocessor line markers;
    # no macro definitions or comments artificially added.
    content="\n".join(flat)
    by_file={k:"\n".join(v) for k,v in by_file.items()}
    deps=sorted(set(shlex.split(dep.read_text().replace("\\\n"," "))[1:]))
    ii.unlink();dep.unlink()
    return {"sha256":hashlib.sha256(content.encode()).hexdigest(),"files":by_file,
            "deps":deps,"lines":len(flat)}
def run_phase(targets,phase):
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        return dict(zip(targets,pool.map(lambda t:preprocess(t,phase),targets)))
def check_phase(result,phase):
    bad={t:r for t,r in result.items() if "error" in r}
    if bad:
        (out/(phase+"-preprocess-errors.json")).write_text(json.dumps(bad,indent=2)+"\n")
        for t,row in bad.items(): print("PREPROCESS_BLOCKED",phase,t,row["error"][:800],flush=True)
    assert not bad,(phase,len(bad))
p49=run_phase(groups[49],"p49");check_phase(p49,"p49")
print("PREPROCESSED_P49_49_ONLY_NO_CODEGEN",flush=True)
subprocess.run(["python3",str(root/"runtime-libcxx-retry/declare-public-locale.py"),str(sdk),str(out)],check=True)
for n in (19,3):
    assert digest(out/"public-locale-declarations.patch")==digest(producers[n]/"public-locale-declarations.patch")
p19=run_phase(groups[19],"p19");check_phase(p19,"p19")
print("PREPROCESSED_P19_19_ONLY_NO_CODEGEN",flush=True)
subprocess.run(["python3",str(root/"runtime-libcxx-filesystem/declare-public-filesystem.py"),str(sdk),str(out)],check=True)
assert digest(out/"public-filesystem-declarations.patch")==digest(producers[3]/"public-filesystem-declarations.patch")
old={**p49,**p19}
final=run_phase(list(old),"p3");check_phase(final,"p3")
print("PREPROCESSED_FINAL_P3_68_ONLY_NO_CODEGEN",flush=True)
rows=[]
for t,a in old.items():
    b=final[t]
    changed=sorted(k for k in set(a["files"])|set(b["files"]) if a["files"].get(k)!=b["files"].get(k))
    # Files under the reconstructed compatibility sysroot are declaration
    # surfaces. Other files changing under identical GN args demonstrate
    # actual preprocessing impact on original source or compiler headers.
    noncompat=[k for k in changed if str(sdk) not in k]
    if a["sha256"]==b["sha256"]:
        classification="identical-flattened-preprocessor-output"
    elif noncompat:
        classification="changed-noncompat-preprocessor-output-revalidate"
    else:
        classification="compat-declarations-only-potential-semantic-impact"
    delta={}
    for k in changed:
        before=a["files"].get(k,"");after=b["files"].get(k,"")
        d=list(difflib.unified_diff(before.splitlines(),after.splitlines(),lineterm="",fromfile="old/"+k,tofile="final/"+k,n=1))
        delta[k]={"old_sha256":hashlib.sha256(before.encode()).hexdigest(),"final_sha256":hashlib.sha256(after.encode()).hexdigest(),"added_lines":sum(x.startswith("+") and not x.startswith("+++") for x in d),"removed_lines":sum(x.startswith("-") and not x.startswith("---") for x in d),"first_diff_lines":d[:120]}
    r={"target":t,"old_profile":49 if t in p49 else 19,"classification":classification,"old_sha256":a["sha256"],"final_sha256":b["sha256"],"old_lines":a["lines"],"final_lines":b["lines"],"changed_files":changed,"changed_noncompat_files":noncompat,"new_dependencies":sorted(set(b["deps"])-set(a["deps"])),"removed_dependencies":sorted(set(a["deps"])-set(b["deps"])),"changed_file_diffs":delta}
    rows.append(r)
    print("PROFILE_RESULT",t,classification,"changed",len(changed),"noncompat",len(noncompat),flush=True)
for t in groups[3]:
    rows.append({"target":t,"classification":"already-built-with-final-profile"})
counts=collections.Counter(r["classification"] for r in rows)
(out/"profile-audit.json").write_text(json.dumps(rows,indent=2)+"\n")
print("PROFILE_AUDIT_COUNTS",json.dumps(counts,sort_keys=True),flush=True)
for x in rows:
    if x["classification"]=="changed-noncompat-preprocessor-output-revalidate":
        print("NONCOMPAT_REVALIDATE",x["target"],x["changed_noncompat_files"],flush=True)
print("NO_OBJECTS_RECOMPILED_PREPROCESS_ONLY",flush=True)
