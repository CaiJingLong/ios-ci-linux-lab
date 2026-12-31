import hashlib,json,struct,zlib,sys,pathlib,zipfile
w,out=map(pathlib.Path,sys.argv[1:])
TARGETS={"_CGAffineTransformMake","_CGPointApplyAffineTransform","_CGSizeApplyAffineTransform","_CGSizeEqualToSize","_atanf","_faccessat","_feof","_ferror","_isxdigit","_mkdirat","_realpath","_realpath$DARWIN_EXTSN","_strsignal","_gettimeofday","_utimes"}
def parse(b):
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]in (2,6)
    n,sz=struct.unpack_from("<II",b,16);off=32;versions=[];symtab=None;dyldinfo=None;dysym=None;libs=[];fix=None
    for _ in range(n):
        c,z=struct.unpack_from("<II",b,off);assert z>=8 and off+z<=32+sz
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        elif c==0x25:versions.append((2,struct.unpack_from("<I",b,off+8)[0])) # LC_VERSION_MIN_IPHONEOS exact legacy platform
        elif c==2:symtab=struct.unpack_from("<IIII",b,off+8)
        elif c==0xb:dysym=struct.unpack_from("<"+"I"*18,b,off+8)
        elif c in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
            j,ts,current,compat=struct.unpack_from("<IIII",b,off+8)
            name=b[off+j:b.index(b"\0",off+j,off+z)].decode()
            libs.append({"install_name":name,"load_command":hex(c),"current_version":current,"compatibility_version":compat})
        elif c==0x80000034:fix=struct.unpack_from("<II",b,off+8)
        off+=z
    assert len(versions)==1 and versions[0][0]==2 and symtab and dysym,(versions,symtab,dysym)
    names=TARGETS
    observations={s:[] for s in names}
    def record(s,ord,weak,source):
        if s not in observations:return
        name=libs[ord-1]["install_name"] if 1<=ord<=len(libs) else None
        observations[s].append({"source":source,"ordinal":ord,"weak_reference":bool(weak),"install_name":name})
    so,ns,st,ss=symtab;start,count=dysym[4:6]
    for i in range(start,start+count):
        ix,t,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+i*16)
        assert t&1 and t&0xe==0
        s=b[st+ix:b.index(b"\0",st+ix,st+ss)].decode()
        record(s,(desc>>8)&255,desc&0x40,"LC_DYSYMTAB.nlist")
    if fix:
        pos,size=fix;f=b[pos:pos+size]
        ver,starts,imports,symbols,count,fmt,sfmt=struct.unpack_from("<IIIIIII",f)
        assert ver==0 and fmt in (1,2,3) and sfmt in (0,1)
        table=f[symbols:] if sfmt==0 else zlib.decompress(f[symbols:])
        for i in range(count):
            if fmt in (1,2):
                v=struct.unpack_from("<I",f,imports+i*(4 if fmt==1 else 8))[0];ord=v&255;weak=(v>>8)&1;ix=v>>9
            else:
                v=struct.unpack_from("<Q",f,imports+i*16)[0];ord=v&65535;weak=(v>>16)&1;ix=v>>32
            s=table[ix:table.index(b"\0",ix)].decode()
            record(s,ord,weak,"LC_DYLD_CHAINED_FIXUPS.import")
    
    return {"mach_o":{"cpu":"arm64","platform":2,"minimum_hex":hex(versions[0][1])},"loaded_libraries":libs,"observed_imports":{s:v for s,v in observations.items() if v}}
SYS="/usr/lib/libSystem.B.dylib"
CG="/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
releases=[
 ("UTM Remote","https://github.com/utmapp/UTM/releases/download/v5.0.9-2/UTM-Remote.ipa","utm.zip","1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b",[
  ("Payload/UTM Remote.app/UTM Remote","36ff1a3a7f4fb6177d554a0bc705de8a6288d50d61882b5a44c71c552387ff63",{"_CGPointApplyAffineTransform":CG,"_feof":SYS,"_ferror":SYS,"_realpath$DARWIN_EXTSN":SYS}),
  ("Payload/UTM Remote.app/Frameworks/gio-2.0.0.framework/gio-2.0.0","f4f4d8204a294100cfb4411b46f68ef65ecb9140652c43ade5c7e16b93065cca",{"_faccessat":SYS,"_feof":SYS,"_ferror":SYS}),
  ("Payload/UTM Remote.app/Frameworks/glib-2.0.0.framework/glib-2.0.0","fc40f3eb016aa4e375b254bc41c7126964ed537f99f6b7089290e71cba0f3e3d",{"_strsignal":SYS}),
  ("Payload/UTM Remote.app/Frameworks/GLESv2.framework/GLESv2","199a180002e055598a42abf5da6adeee4722ae4d42d590840573b95995597424",{"_atanf":SYS}),
  ("Payload/UTM Remote.app/Frameworks/gcrypt.20.framework/gcrypt.20","fe7e64112459ddf6b0fa48e28fb2aae41ecd657d25af9f7dac04f62578b59bc7",{"_isxdigit":None})]),
 ("iSH","https://github.com/ish-app/ish/releases/download/builds/494/iSH.ipa","ish.zip","74b22a209340c5dc6e94975d8c07e4814ae2299dfe0b62cfa22640090d80f36c",[
  ("Payload/iSH.app/iSH","c4b4d502c8b9dd02e1b02d008f4323d5ac3d8177d345de68040c1df674e9639e",{"_mkdirat":SYS})])]
records=[]
for project,url,name,digest,members in releases:
 f=w/name; assert hashlib.sha256(f.read_bytes()).hexdigest()==digest
 with zipfile.ZipFile(f) as z:
  for p,sha,expected in members:
   b=z.read(p);assert hashlib.sha256(b).hexdigest()==sha
   m=parse(b)
   for symbol,provider in expected.items():
    observed=m["observed_imports"][symbol]; assert observed and all(x["install_name"]==provider and not x["weak_reference"] for x in observed),(symbol,observed)
    if project=="UTM Remote" and provider: assert {x["source"] for x in observed}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"}
   records.append({"project":project,"release_url":url,"release_sha256":digest,"binary_path":p,"binary_sha256":sha,**m})
out.mkdir(parents=True,exist_ok=True)
actual={s for m in records for s,v in m["observed_imports"].items() if any(x["install_name"] for x in v)}
(out/"independent-ios-import-evidence.json").write_text(json.dumps({"records":records,"actual_provider_observed":sorted(actual),"scope":"Independent public iPhoneOS release observations only; no Apple SDK distribution or system export table or runtime proof. Unassigned ordinal 0 is not a provider."},indent=2,sort_keys=True)+"\n")
print("INDEPENDENT_PROVIDER_OBSERVED",sorted(actual))
import urllib.request,hashlib,re
pins=[
 ("Libc","71bbe350ab79eef58113991d817ccc6165061a64","include/_ctype.h","a92e1589026233f1b4fa45ab92fab8a71e4b6845",["_EXTERNALIZE_CTYPE_INLINES_TOP_","__DARWIN_CTYPE_TOP_inline","isxdigit(int _c)","__isctype(_c, _CTYPE_X)"]),
 ("Libc","71bbe350ab79eef58113991d817ccc6165061a64","locale/isctype.c","08dbab4ee5e6c1d189349c59b9b065f69cb7d890",["#define _EXTERNALIZE_CTYPE_INLINES_TOP_","#include <ctype.h>"]),
 ("Libc","71bbe350ab79eef58113991d817ccc6165061a64","Libc.xcodeproj/project.pbxproj","605df4949bd5e140617480f55ef35f22ad09de0f",["C9C2A94C138DFFD900287F00","C9C2A949138DFFD900287F00","C9FA32C8138E41800089A94B","isctype.c in Sources","libsystem_c.dylib"]),
 ("Libc","71bbe350ab79eef58113991d817ccc6165061a64","xcodescripts/libc.xcconfig","0e8cff8c957b035b585a965a05a998b8daa5525a",["LD_DYLIB_INSTALL_NAME","/usr/lib/system/"]),
 ("Libsystem","c23b51183e46e613375dc7639fb4bf11fbf59ba8","requiredlibs","9737e70ff2b55f5b73968970fb605e8c8242ffad",["system_c"]),
 ("Libsystem","c23b51183e46e613375dc7639fb4bf11fbf59ba8","xcodescripts/linker_arguments.sh","ceb43cf07346241c598230dd78834cdd3269bd94",["-reexport-l","requiredlibs"])]
source_proof=[]
data={}
for repo,pin,path,blob,need in pins:
 url=f"https://raw.githubusercontent.com/apple-oss-distributions/{repo}/{pin}/{path}"
 with urllib.request.urlopen(url,timeout=40) as r:b=r.read()
 assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob
 t=b.decode();data[path]=t
 for needle in need:
  # Ignore spacing only, not content.
  assert re.sub(r"\s+","",needle) in re.sub(r"\s+","",t),(path,needle)
 source_proof.append({"url":url,"git_blob":blob,"checks":need})
p=data["Libc.xcodeproj/project.pbxproj"]
def body(id):
 m=re.search(r"(?m)^\t\t"+id+r" /\*[^\n]*?\*/ = \{(.*?)^\t\t\};",p,re.S|re.M)
 assert m,id
 return m.group(1)
assert "C9C2A949138DFFD900287F00" in body("C9C2A94C138DFFD900287F00")
assert "isctype.c in Sources" in body("C9C2A949138DFFD900287F00")
assert "C9C2A94C138DFFD900287F00" in body("C9FA32C8138E41800089A94B")
assert "C9FA32C8138E41800089A94B" in body("C9D9432E138DB73300FB7ACC")
(out/"source-backed-isxdigit.json").write_text(json.dumps({"symbol":"_isxdigit","candidate_install_name":SYS,"evidence_kind":"public-source externalized C function, not observed binary provider","chain":["Libc top-level inline isxdigit","locale/isctype.c _EXTERNALIZE_CTYPE_INLINES_TOP_","Base Sources","libsystem_c.dylib","Libsystem required system_c reexport"],"sources":source_proof},indent=2)+"\n")
print("SOURCE_BACKED_C_EXTERNALIZATION_ISXDIGIT")
