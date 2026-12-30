import pathlib,subprocess,json,collections,sqlite3,sys,re,csv,hashlib,posixpath
build,out,idx=map(pathlib.Path,sys.argv[1:]);build=build.resolve();out=out.resolve()
def write(name,v): (out/name).write_text(json.dumps(v,indent=2)+"\n")
def ninja(*args): return subprocess.check_output(["ninja","-C",str(build),"-t",*args],text=True)
def splitpath(s):
    # GN emits concrete paths in build statements. Preserve escaped literal
    # Ninja delimiters; reject unexpanded variables rather than infer paths.
    s=s.replace("$$","\x01").replace("$ ","\x02").replace("$:","\x03")
    assert "$" not in s,s
    return [w.replace("\x01","$").replace("\x02"," ").replace("\x03",":") for w in s.split()]
def logical(text):
    buf=""
    for line in text.splitlines():
        if buf: line=buf+line.lstrip()
        if line.endswith("$") and not line.endswith("$$"):buf=line[:-1];continue
        buf="";yield line
    assert not buf
edges={};rules={};files=[]
def scan(path):
    if path in files:return
    files.append(path)
    assert path.is_file(),path
    lines=list(logical(path.read_text()))
    for i,line in enumerate(lines):
        if line.startswith(("include ","subninja ")):
            child=splitpath(line.split(" ",1)[1]);assert len(child)==1
            scan((build/child[0]).resolve());continue
        if line.startswith("rule "):
            props={};j=i+1
            while j<len(lines) and lines[j].startswith("  "):
                k,sep,v=lines[j].strip().partition(" =");assert sep;props[k]=v.lstrip();j+=1
            name=line[5:];assert name not in rules or props==rules[name],(name,path)
            rules[name]=props
        if not line.startswith("build "):continue
        t=line[6:];m=re.search(r"(?<!\$): ",t);assert m,(path,i,t)
        o=splitpath(t[:m.start()]);rhs=splitpath(t[m.end():]);assert rhs
        groups={"explicit":[],"implicit":[],"order_only":[],"validations":[]};kind="explicit"
        for w in rhs[1:]:
            if w in ("|","||","|@"):kind={"|":"implicit","||":"order_only","|@":"validations"}[w]
            else:groups[kind].append(posixpath.normpath(w))
        props={};j=i+1
        while j<len(lines) and lines[j].startswith("  "):
            k,sep,v=lines[j].strip().partition(" =");assert sep;props[k]=v.lstrip();j+=1
        e={"rule":rhs[0],"outputs":[posixpath.normpath(w) for w in o if w!="|"],"inputs":groups,"bindings":props,"ninja_file":str(path.relative_to(build)),"line":i+1}
        for w in e["outputs"]:
            assert w not in edges,(w,path);edges[w]=e
scan(build/"build.ninja")
link="libFlutter.dylib";assert link in edges
e=edges[link];r=rules[e["rule"]]
write("real-link-edge.json",{"edge":e,"rule":r})
# Ninja implements in_newline as explicit dependency vector only (graph.cc).
# Exact path bytes remain unquoted because actual GN link paths are plain.
assert r["rspfile_content"] in ("$in_newline","${in_newline}"),r
members=e["inputs"]["explicit"]
assert members and all(re.fullmatch(r"[A-Za-z0-9_./+@%-]+",x) for x in members),members
query=(out/"link-query.txt").read_text()
# Independent Ninja query cross-check of parsed explicit edge order.
before=query.split("  outputs:",1)[0].splitlines()
actual=[]
for ln in before:
    if ln.startswith("    ") and not ln.strip().startswith("|"):actual.append(ln.strip())
assert actual==members,(actual[:10],members[:10],len(actual),len(members))
(out/"libFlutter.dylib.rsp.exact-in_newline").write_bytes("\n".join(members).encode())
write("real-solink-filelist.json",{"rule":e["rule"],"ordered_explicit_inputs":members,"implicit_inputs":e["inputs"]["implicit"],"order_only":e["inputs"]["order_only"],"validations":e["inputs"]["validations"],"bindings":e["bindings"],"command":(out/"link-command.txt").read_text(),"rspfile_expansion_rule":r["rspfile_content"],"query_explicit_order_matches":True})
visited=set();leaves=set();stack=[link]
while stack:
    t=stack.pop()
    if t in visited:continue
    visited.add(t)
    if t not in edges:leaves.add(t);continue
    for v in edges[t]["inputs"].values():stack.extend(v)
# All direct filelist objects + original archive ordered constituents constitute
# the link-input object scope; generated headers/host tools are build dependencies only.
archives={};linkobjs=set();other=[]
def archive(t):
    assert t in edges,t
    a=edges[t];rule=rules[a["rule"]]
    assert "alink" in a["rule"] or " ar " in rule.get("command",""),(t,a["rule"],rule)
    ordered=a["inputs"]["explicit"];assert ordered
    q=ninja("query",t);(out/("archive-query-"+t.replace("/","_")+".txt")).write_text(q)
    qa=[l.strip() for l in q.split("  outputs:",1)[0].splitlines() if l.startswith("    ") and not l.strip().startswith("|")]
    assert qa==ordered,(t,qa[:10],ordered[:10])
    archives[t]={"edge":a,"rule":rule,"ordered_members":ordered,"query_order_matches":True}
    for x in ordered:
        if x.endswith(".a"):archive(x)
        elif x.endswith(".o"):linkobjs.add(x)
        else:other.append(x)
for t in members:
    if t.endswith(".a"):archive(t)
    elif t.endswith(".o"):linkobjs.add(t)
    else:other.append(t)
write("original-link-archives.json",archives)
# Include alink edges not directly linked but necessary host or generated tool.
all_archives={}
for t in sorted(visited):
    if t.endswith(".a") and t in edges:
        a=edges[t];all_archives[t]={"rule":a["rule"],"ordered_explicit_inputs":a["inputs"]["explicit"],"link_input_archive":t in archives}
write("all-transitive-archive-edges.json",all_archives)
write("all-transitive-original-edges.json",{t:edges[t] for t in sorted(visited) if t in edges})
write("all-transitive-leaves.json",sorted(leaves))
db=next(idx.rglob("symbol-provider-index.sqlite"));c=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True);c.row_factory=sqlite3.Row
cols=[x[1] for x in c.execute("pragma table_info(objects)")]
mcols=[x[1] for x in c.execute("pragma table_info(mappings)")]
assert "kind" in cols and "target" in mcols
rows=[]
for t in sorted(linkobjs):
    edge=edges.get(t);assert edge,(t,"missing generating edge")
    rule=edge["rule"]
    actual= [dict(v) for v in c.execute("SELECT mappings.*,objects.kind,objects.status AS object_status FROM mappings JOIN objects USING(sha256) WHERE target=?",(t,))]
    valid=[x for x in actual if x["kind"] in ("macho-ios-arm64-min15","llvm-bitcode-ios-arm64-min15")]
    swift=any(x.endswith(".swift") for x in edge["inputs"]["explicit"]) or "swift" in rule.lower()
    rows.append({"target":t,"rule":rule,"scope":"swift-device" if swift else "host-object" if t.startswith(("clang_x64/","clang_arm64/")) else "device-object","original_inputs":edge["inputs"],"old_index_candidates":valid,"old_index_status":"has-target-payload" if valid else "not-in-old-index","profile_compatible":None})
write("ordered-link-object-census.json",rows)
with (out/"ordered-link-object-census.csv").open("w",newline="") as f:
    w=csv.writer(f);w.writerow(["target","rule","scope","old_index_status","candidate_count","profile_compatible"])
    for z in rows:w.writerow([z["target"],z["rule"],z["scope"],z["old_index_status"],len(z["old_index_candidates"]),"not-established"])
summary={"direct_ordered_filelist_entries":len(members),"direct_objects":sum(t.endswith(".o") for t in members),"direct_archives":sum(t.endswith(".a") for t in members),"other_filelist_inputs":other,"unique_link_object_members":len(linkobjs),"link_archives":len(archives),"all_transitive_archives":len(all_archives),"transitive_graph_nodes":len(visited),"transitive_source_or_external_leaves":len(leaves),"graph_ninja_files":len(files),"scope":dict(collections.Counter(x["scope"] for x in rows)),"old_index_status":dict(collections.Counter(x["old_index_status"] for x in rows)),"profile_compatibility_not_established":True,"link_run":False,"source_compile_run":False,"rsp_sha256":hashlib.sha256((out/"libFlutter.dylib.rsp.exact-in_newline").read_bytes()).hexdigest()}
write("summary.json",summary);print("ACTUAL_FINAL_LINK_GRAPH_SUMMARY",json.dumps(summary),flush=True)
print("ACTUAL_FINAL_LINK_COMMAND",(out/"link-command.txt").read_text().strip(),flush=True)
print("ACTUAL_FINAL_LINK_ARCHIVES",json.dumps({t:len(a["ordered_members"]) for t,a in archives.items()}),flush=True)
