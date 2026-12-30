#!/usr/bin/env python3
"""Read exact existing artifacts; no compiler, archive production, or source rebuild."""
import collections,hashlib,io,json,pathlib,re,struct,sys,tarfile,zipfile
base,out=map(pathlib.Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
want={"__Z12gettimeofdayP7timevalPv","__Z4openPKciz","_gettimeofday","_open"}
def undef(b):
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    off=32;table=None;vs=[]
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        cmd,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=len(b)
        if cmd==2:table=struct.unpack_from("<IIII",b,off+8)
        if cmd==0x32:vs.append(struct.unpack_from("<II",b,off+8))
        off+=n
    assert vs==[(2,0xf0000)]
    if table is None:return set()
    so,ns,st,ss=table;u=set()
    assert so+16*ns<=len(b) and st+ss<=len(b)
    for i in range(ns):
        x,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
        if typ&0xe0 or not typ&1 or not x or typ&0x0e or val!=0:continue
        end=b.find(b"\0",st+x,st+ss);assert end>=0
        u.add(b[st+x:end].decode("utf-8"))
    return u
def ar_members(b):
    assert b[:8]==b"!<arch>\n";i=8;members={}
    while i<len(b):
        h=b[i:i+60];assert len(h)==60 and h[-2:]==b"`\n"
        name=h[:16].decode().strip();size=int(h[48:58]);data=b[i+60:i+60+size];assert len(data)==size
        if name.startswith("#1/"):
            n=int(name[3:]);name=data[:n].rstrip(b"\0").decode();data=data[n:]
        elif name.endswith("/"):name=name[:-1]
        i+=60+size+(size%2)
        if name.startswith("__.SYMDEF") or name in ("","/"):continue
        assert name not in members,name
        members[name]=data
    return members
def zopen(label):return zipfile.ZipFile(base/(label+".zip"))
dart=zopen("dart");tbytes=dart.read("native/dart-aot-native-device-objects.tar.gz")
assert sha(tbytes)=="3111ac55a24a5107cd31e1f57610ce8c8dc8a2ddfbbc94ee726b959e3332ad62"
with tarfile.open(fileobj=io.BytesIO(tbytes),mode="r:gz") as t:
    dm=json.load(t.extractfile("native-device-object-manifest.json"))["objects"];assert len(dm)==534
    dmap={}
    for i,r in enumerate(dm):
        rel=r["path"];b=t.extractfile(rel).read();assert sha(b)==r["sha256"]
        name=f"{i:03d}-"+pathlib.Path(rel).name
        dmap[name]={"source_target":rel,"sha256":r["sha256"],"wanted":sorted(undef(b)&want)}
def report(host):
    rep=zopen("repair-"+host);rv=zopen("runtime-"+host);tv=zopen("tonic-"+host);av=zopen("active-"+host)
    repaired={}
    for group in ("tonic","dart"):
        m=json.loads(rep.read(group+"-repair-manifest.json"));b=rep.read(group+"-corrected-native.o")
        assert sha(b)==m["new_native_sha256"];assert m["defined_identical"]
        assert m["new_symbol"] in undef(b) and m["old_symbol"] not in undef(b)
        repaired[group]=(m,b)
    rrows=json.loads(rv.read("flutter-runtime-device-stage-manifest.json"))["objects"]
    trows=json.loads(tv.read("tonic-device-stage-manifest.json"))["objects"]
    def rowsmap(z,rows,prefix):
        m={}
        for r in rows:
            if "native_sha256" not in r:continue
            b=z.read(prefix+"/"+r["target"]);assert sha(b)==r["native_sha256"]
            m[pathlib.Path(r["target"]).name]={"source_target":r["target"],"sha256":sha(b),"wanted":sorted(undef(b)&want)}
        return m
    rmap=rowsmap(rv,rrows,"flutter-runtime-native");tmap=rowsmap(tv,trows,"tonic-native")
    m,b=repaired["tonic"];n=pathlib.Path(m["target"]).name
    assert tmap[n]["sha256"]==m["old_native_sha256"]
    tmap[n]={"source_target":m["target"],"sha256":sha(b),"wanted":sorted(undef(b)&want)}
    d=dict(dmap)
    m,b=repaired["dart"];n=next(n for n,r in d.items() if r["source_target"]==m["target"])
    assert d[n]["sha256"]==m["old_native_sha256"]
    d[n]={"source_target":m["target"],"sha256":sha(b),"wanted":sorted(undef(b)&want)}
    am=json.loads(av.read("final-profile-manifest.json"));archive=av.read("libFlutterLibcxxCompatibleIOS70.a")
    assert sha(archive)==am["active_ios_archive_sha256"]
    hashes={r["name"]:r["native_sha256"] for r in am["members"] if r["name"]!=am["inactive_alternate"]}
    members=ar_members(archive);assert set(members)==set(hashes)
    amap={}
    for n,b in members.items():
        assert sha(b)==hashes[n]
        amap[n]={"source_target":"active70:"+n,"sha256":sha(b),"wanted":sorted(undef(b)&want)}
    maps={"libFlutterRuntime18.a":rmap,"libFlutterTonicCABIRepaired.a":tmap,"libDart534CABIRepaired.a":d,"libFlutterLibcxxCompatibleIOS70.a":amap}
    loaded=set()
    for l in rep.read("corrected-after.why-load.txt").decode().splitlines():
        q=re.fullmatch(r"([^()]+\.a)\(([^()]+\.o)\)",l);assert q,l
        loaded.add((pathlib.Path(q[1]).name,q[2]))
    assert len(loaded)==359
    result={s:[] for s in sorted(want)}
    for group,n in sorted(loaded):
        r=maps[group][n]
        for s in r["wanted"]:
            result[s].append({"archive":group,"member":n,**r})
    oldset=set(rep.read("exact-before.undefined.txt").decode().splitlines())
    newset=set(rep.read("corrected-after.undefined.txt").decode().splitlines())
    assert len(oldset)==249 and len(newset)==251 and newset-oldset=={"_gettimeofday","_open"} and not oldset-newset
    print("ACTUAL_LINK",host,len(oldset),len(newset),"LOADED",len(loaded),flush=True)
    raw=rep.read("corrected-after.log").decode()
    for s,rows in result.items():
        print("ACTUAL_LOADED_IMPORT_REFERENCES",host,s,len(rows),[r["source_target"] for r in rows],flush=True)
        assert rows
        # Exact linker references as supplementary evidence, plus complete
        # symbol-table inventory above for all loaded members.
        pattern=r"(?m)^.*undefined symbol: "+re.escape(s)+r"\s*$"
        m=re.search(pattern,raw);assert m,s
        excerpt=raw[m.start():].split("ld64.lld: error:",2)
        (out/(host+"-"+s+".linker.txt")).write_text(excerpt[0]+"ld64.lld: error:"+excerpt[1] if len(excerpt)>1 else excerpt[0])
    (out/(host+"-loaded-reference-inventory.json")).write_text(json.dumps(result,indent=2)+"\n")
    return {s:{r["source_target"] for r in rows} for s,rows in result.items()}
x=report("x64");a=report("arm64")
assert x==a,(x,a)
print("HOST_LOADED_IMPORT_TARGET_SETS_IDENTICAL",True,flush=True)
