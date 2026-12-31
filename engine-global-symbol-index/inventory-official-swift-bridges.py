#!/usr/bin/env python3
"""Read only bounded public Flutter official ZIP directory/metadata ranges.
No framework binary or Apple SDK download, extraction, execution or redistribution.
"""
import hashlib, io, json, os, pathlib, plistlib, re, subprocess, sys, urllib.request, zipfile

ENGINE="95122026668d749d712dbdb069255e7385e5029f"
FRAMEWORK_TAG_COMMIT="493b58a7f990b9f69491a0116208c713946ece77"
REPO="CaiJingLong/ios-ci-linux-lab"
BASE=f"https://storage.googleapis.com/flutter_infra_release/flutter/{ENGINE}"
PRIOR=18290682046
PRIOR_SHA="eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
OUT,TMP=map(pathlib.Path,sys.argv[1:]);OUT.mkdir(parents=True);TMP.mkdir(parents=True)
def write(p,obj):p.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def fh(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def gethead(h):
    return {k:h.get(k) for k in ("Content-Length","Content-Type","ETag","Last-Modified","x-goog-generation","x-goog-metageneration","x-goog-hash","Accept-Ranges")}
class RangeReader:
    # zipfile seeks to the end record, then only the central directory.
    # Read selected public metadata entries only, with total cap enforced.
    CAP=4*1024*1024
    def __init__(self,url):
        self.url=url;assert url.startswith(BASE+"/")
        self.downloaded=0;self.pos=0;self.requests=[]
        req=urllib.request.Request(url,headers={"Accept-Encoding":"identity"},method="HEAD")
        with urllib.request.urlopen(req,timeout=40) as f:
            assert f.geturl()==url and f.status==200
            self.metadata=gethead(f.headers)
            self.size=int(f.headers["Content-Length"])
            assert self.size>1024
        self.generation=self.metadata.get("x-goog-generation")
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        new=offset if whence==0 else self.pos+offset if whence==1 else self.size+offset
        if new<0:raise OSError("invalid seek")
        self.pos=new;return new
    def read(self,n=-1):
        if self.pos>=self.size:return b""
        if n<0:n=self.size-self.pos
        else:n=min(n,self.size-self.pos)
        if n==0:return b""
        assert 0<n<=self.CAP-self.downloaded,("range exceeds cap; refused",n,self.downloaded)
        start=self.pos;end=start+n-1
        hdr={"Accept-Encoding":"identity","Range":f"bytes={start}-{end}"}
        # Pin generation between all requests; GCS conditional ETag for mutable
        # objects if generation metadata unavailable.
        if self.generation:hdr["x-goog-if-generation-match"]=self.generation
        elif self.metadata.get("ETag"):hdr["If-Match"]=self.metadata["ETag"]
        req=urllib.request.Request(self.url,headers=hdr)
        with urllib.request.urlopen(req,timeout=40) as f:
            assert f.geturl()==self.url
            # Never consume a full archive if server ignores Range.
            assert f.status==206,("server ignored range; body not read",f.status)
            cr=f.headers.get("Content-Range")
            assert cr==f"bytes {start}-{end}/{self.size}",("unexpected Content-Range",cr)
            assert not self.generation or f.headers.get("x-goog-generation")==self.generation
            data=f.read(n+1)
            assert len(data)==n
        self.pos+=n;self.downloaded+=n;self.requests.append([start,end,n])
        return data
    def close(self):pass
def previous_metadata():
    base=f"repos/{REPO}/actions/artifacts/{PRIOR}"
    m=json.loads(subprocess.check_output(["gh","api",base],timeout=45))
    assert m["id"]==PRIOR and m["digest"]=="sha256:"+PRIOR_SHA and not m["expired"]
    p=TMP/"prior-audit.zip"
    assert m["size_in_bytes"]<=10*1024*1024,"prior audit not metadata sized; refuse full read"
    with p.open("wb") as f:subprocess.run(["gh","api",base+"/zip"],stdout=f,check=True,timeout=90)
    assert p.stat().st_size==m["size_in_bytes"] and fh(p)==PRIOR_SHA
    candidates=[]
    def scan(v,loc):
        if isinstance(v,dict):
            # Record only scalar artifact identity fields; not system symbol
            # lists or Apple SDK contents.
            ident={k:x for k,x in v.items() if isinstance(x,(str,int,bool,float)) and
                   re.search(r"url|sha|digest|bytes|size|engine|version|archive|storage|revision|mode",k,re.I)}
            values=[x for x in ident.values() if isinstance(x,str)]
            if any(ENGINE in x or "storage.googleapis.com/flutter_infra_release/flutter/" in x for x in values):candidates.append({"location":loc,"fields":ident})
            for k,x in v.items():
                if isinstance(x,(dict,list)):scan(x,loc+"/"+str(k))
        elif isinstance(v,list):
            for i,x in enumerate(v):
                if isinstance(x,(dict,list)):scan(x,loc+"/"+str(i))
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        for n in names:
            info=z.getinfo(n)
            if n.endswith(".json") and info.file_size<=3*1024*1024:
                try:scan(json.loads(z.read(n)),n)
                except (ValueError,UnicodeError):pass
            elif n.endswith(".txt") and info.file_size<=64*1024:
                txt=z.read(n).decode(errors="replace")
                for line in txt.splitlines():
                    if ("storage.googleapis.com/flutter_infra_release/flutter/" in line or ENGINE in line) and len(line)<=512:
                        candidates.append({"location":n,"line":line})
    p.unlink()
    return {"artifact_id":PRIOR,"zip_sha256":PRIOR_SHA,"metadata":{k:m.get(k) for k in ("name","size_in_bytes","expires_at","workflow_run")},
            "files":names,"official_identity_evidence":candidates}

prior=previous_metadata()
write(OUT/"prior-official-import-audit-metadata.json",prior)
print("PREVIOUS_OFFICIAL_METADATA",json.dumps(prior),flush=True)
records=[]
for mode in ("ios-release","ios-profile","ios"):
    url=f"{BASE}/{mode}/artifacts.zip";reader=RangeReader(url)
    with zipfile.ZipFile(reader) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        assert len(names)==len(set(names)) and len(names)<20000
        headers=[n for n in names if re.search(r"(?:^|/)Headers/[^/]+\.h$",n,re.I)]
        modulemaps=[n for n in names if n.lower().endswith("module.modulemap")]
        generated_headers=[n for n in names if re.search(r"(^|/)(InternalFlutterSwift(?:Common)?(?:-Swift)?\.h|[^/]+-Swift\.h)$",n,re.I)]
        swift_related=[n for n in names if re.search(r"(InternalFlutterSwift|\.swift(interface|module|doc|sourceinfo|deps|constvalues)|\.abi\.json|\.SwiftFileList)",n,re.I)]
        nested_zip=[n for n in names if n.lower().endswith(".zip")]
        info_names=[n for n in names if re.search(r"Flutter\.xcframework/Info\.plist$",n,re.I)]
        package_meta=[]
        for n in modulemaps+info_names:
            i=z.getinfo(n);assert i.file_size<=65536 and i.compress_size<=65536
            b=z.read(n);row={"path":n,"sha256":hashlib.sha256(b).hexdigest(),"crc32":f"{i.CRC:08x}"}
            if n.endswith(".plist"):
                d=plistlib.loads(b)
                row["available_libraries"]=[{k:v for k,v in lib.items() if k in ("LibraryIdentifier","LibraryPath","HeadersPath","SupportedArchitectures","SupportedPlatform","SupportedPlatformVariant","BinaryPath")} for lib in d.get("AvailableLibraries",[])]
            else:row["modulemap"]=b.decode("utf-8")
            package_meta.append(row)
        # No binary or header extraction; central directory path+CRC/size only.
        manifest=[{"path":i.filename,"size":i.file_size,"compressed_size":i.compress_size,"crc32":f"{i.CRC:08x}"} for i in infos]
        write(OUT/f"{mode}-zip-central-directory.json",manifest)
    assert reader.downloaded<=reader.CAP
    record={"mode":mode,"url":url,"official_object_metadata":reader.metadata,"archive_size":reader.size,
            "range_bytes_read":reader.downloaded,"range_requests":reader.requests,
            "entry_count":len(names),"header_entries":headers,"modulemap_entries":modulemaps,
            "generated_header_candidates":generated_headers,"swift_related_entries":swift_related,
            "nested_zip_entries":nested_zip,"public_package_metadata":package_meta}
    records.append(record)
    print("OFFICIAL_ENGINE_ZIP_INVENTORY",json.dumps({k:v for k,v in record.items() if k not in ("range_requests","header_entries")}|{"header_entry_count":len(headers),"unique_header_basenames":sorted({pathlib.PurePosixPath(n).name for n in headers})}),flush=True)
summary={"release_tag":"3.50.3","release_tag_commit":FRAMEWORK_TAG_COMMIT,"engine_revision":ENGINE,
         "official_flutter_tool_path_source":f"https://github.com/flutter/flutter/blob/{ENGINE}/packages/flutter_tools/lib/src/flutter_cache.dart#L903-L907",
         "official_flutter_tool_engine_url_source":f"https://github.com/flutter/flutter/blob/{ENGINE}/packages/flutter_tools/lib/src/cache.dart#L1059-L1078",
         "release_engine_version_source":"https://github.com/flutter/flutter/blob/3.50.3/bin/internal/engine.version",
         "prior_official_import_audit":prior,"packages":records,
         "total_official_range_bytes":sum(r["range_bytes_read"] for r in records),
         "boundary":"Only official public ZIP central directories and small Flutter modulemap/xcframework Info.plist metadata read. No full ZIP, framework binary, generated header or Apple SDK copied or distributed; full ZIP SHA not independently recomputed by range scan."}
write(OUT/"summary.json",summary)
print("SWIFT_HEADER_INVENTORY_SUMMARY",json.dumps({"engine_revision":ENGINE,"release_tag_commit":FRAMEWORK_TAG_COMMIT,
   "total_official_range_bytes":summary["total_official_range_bytes"],
   "packages":[{"mode":r["mode"],"archive_size":r["archive_size"],"range_bytes":r["range_bytes_read"],"entries":r["entry_count"],
                "generated_headers":r["generated_header_candidates"],"swift_related":r["swift_related_entries"],"nested_zip":r["nested_zip_entries"]} for r in records]}),flush=True)
