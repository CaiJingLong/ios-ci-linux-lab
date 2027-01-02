import pathlib,subprocess,json,collections,sqlite3,sys,re,csv,hashlib
build,out,canonical,config=map(pathlib.Path,sys.argv[1:]);build=build.resolve();out=out.resolve()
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
            else:groups[kind].append(w)
        props={};j=i+1
        while j<len(lines) and lines[j].startswith("  "):
            k,sep,v=lines[j].strip().partition(" =");assert sep;props[k]=v.lstrip();j+=1
        e={"rule":rhs[0],"outputs":[w for w in o if w!="|"],"inputs":groups,"bindings":props,"ninja_file":str(path.relative_to(build)),"line":i+1}
        for w in e["outputs"]:
            assert w not in edges,(w,path);edges[w]=e
scan(build/"build.ninja")
links=[t for t in edges if pathlib.PurePosixPath(t).name=="libFlutter.dylib"]
assert len(links)==1,links
link=links[0]
print("PRODUCT_REAL_NINJA_LINK_TARGET",link,flush=True)
e=edges[link];r=rules[e["rule"]]
write("real-link-edge.json",{"edge":e,"rule":r})
# Ninja implements in_newline as explicit dependency vector only (graph.cc).
# Exact path bytes remain unquoted because actual GN link paths are plain.
assert r["rspfile_content"] in ("$in_newline","${in_newline}"),r
members=e["inputs"]["explicit"]
assert members and all(re.fullmatch(r"[A-Za-z0-9_./+@%-]+",x) for x in members),members
query=ninja("query",link);(out/"link-query.txt").write_text(query)
# Independent Ninja query cross-check of parsed explicit edge order.
before=query.split("  outputs:",1)[0].splitlines()
actual=[]
for ln in before:
    if ln.startswith("    ") and not ln.strip().startswith("|"):actual.append(ln.strip())
assert actual==members,(actual[:10],members[:10],len(actual),len(members))
(out/"libFlutter.dylib.rsp.exact-in_newline").write_bytes("\n".join(members).encode())
write("real-solink-filelist.json",{"rule":e["rule"],"ordered_explicit_inputs":members,"implicit_inputs":e["inputs"]["implicit"],"order_only":e["inputs"]["order_only"],"validations":e["inputs"]["validations"],"bindings":e["bindings"],"command":next(x for x in ninja("commands",link).splitlines() if "-Wl,-filelist,./libFlutter.dylib.rsp" in x),"rspfile_expansion_rule":r["rspfile_content"],"query_explicit_order_matches":True})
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

old=json.loads(canonical.read_text());cfg=json.loads(config.read_text())
assert len(old["ordered_filelist"])==3005 and len(old["targetmap"])==3077
expected_removed=set(cfg["removed_dart_targets"])
old_order=old["ordered_filelist"];new_order=members
assert len(set(new_order))==len(new_order)
removed_direct=set(old_order)-set(new_order);new_direct=set(new_order)-set(old_order)
expanded=[]
for t in new_order:
 if t in archives:expanded.extend(archives[t]["ordered_members"])
 else:expanded.append(t)
old_slots={x["target"] for x in old["targetmap"]};new_slots=set(expanded)
assert len(new_slots)==len(expanded)
actual_removed=old_slots-new_slots;actual_added=new_slots-old_slots
expected_order=[x for x in old_order if x not in expected_removed]
gate={
 "status":"actual_product_ninja_rsp_reconstructed_no_link",
 "direct_ordered_filelist_entries":len(new_order),
 "direct_ordered_filelist_sha256":hashlib.sha256((out/"libFlutter.dylib.rsp.exact-in_newline").read_bytes()).hexdigest(),
 "expanded_unique_link_slots":len(new_slots),
 "removed_direct":sorted(removed_direct),"added_direct":sorted(new_direct),
 "removed_expanded":sorted(actual_removed),"added_expanded":sorted(actual_added),
 "relative_order_matches_legacy_without_removed":new_order==expected_order,
 "archive_membership_same_as_legacy":{k:archives[k]["ordered_members"]==old["original_archives"][k]["ordered_members"] for k in archives},
 "rule":e["rule"],"rspfile_content":r["rspfile_content"],"query_explicit_order_matches":True,
 "ordered_expanded":expanded,
 "link_run":False
}
write("product-rsp-census.json",gate)
# Keep measured evidence even if the expected product graph differs.
assert actual_removed==expected_removed and not actual_added,(len(actual_removed),len(actual_added))
assert removed_direct==expected_removed and not new_direct and new_order==expected_order
assert set(archives)==set(old["original_archives"]) and all(gate["archive_membership_same_as_legacy"].values())
print("PRODUCT_FRESH_RSP",json.dumps({k:v for k,v in gate.items() if k not in ("ordered_expanded","removed_expanded","removed_direct")},sort_keys=True),flush=True)
