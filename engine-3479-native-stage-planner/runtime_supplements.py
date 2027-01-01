#!/usr/bin/env python3
"""Admit exact original-source old CRT + source-compatible Swift56 runtime archive.

Supplemental evidence only, no original slot credit or synthetic implementation.
"""
import hashlib,json,pathlib,struct,subprocess,zipfile
import admission as a
import planner as p
import strict_native as s
import strict_execute as e

CRT={"artifact_id":18416032193,"zip_bytes":84582,"zip_sha256":"0c3730f561a7375797998175bbd62ba4e822b99549338a9456884b9afedcc210","expires_at":None}
CRT_MANIFEST="e79569fdcd4132718947fb849201dba92addeef1da707b47bb527d12a1d80460"
CRT_NATIVE="ed7de6759a6870c357e7717a135609d9ac5da3962a47de7c9f3d57f232e4e72d"
CRT_WRAPPER_TARGET="obj/flutter/shell/platform/darwin/common/availability_version_check.availability_version_check.o"
CRT_WRAPPER_SHA="0d310e870b7fac689e43de58401745a60e3a3435f6c36a5c000cca0fb7b5f9a2"
SWIFT={"artifact_id":18335589246,"zip_bytes":109422,"zip_sha256":"c50e35b6fa3ac8ac4893db764361298dfde8b1a4db455a7fc4ba2417535910c0","expires_at":None}
SWIFT_ARCHIVE_SHA="6cf8f66ae2b611d5a08d4bfd5efdff7b2d30e505cdd0e2437dcd1e9956901b8e"
SWIFT_SUMMARY_SHA="e2d7fa2335954de446e3ceb18c7928939a9e28a7467b9d8b0d098ab4c8482092"
SWIFT_PROFILE_SHA="fe80b5a5aa84b817090b6b6b7c7b46047c014084b497b68e3fbb52278b0dbf1f"
SWIFT_COMPILER="9456e95bcbf73849dde44c90e94c6e4f747f72b35f70891eb7ea8562a2aea202"
SWIFT_COMPILER_FILE_SHA="278e25ac91d0604343aa048d6c84ddb7e8fe499b44390836252bf8704a4f0e34"
SWIFT_SOURCE="51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2"
SWIFT_OLD_SUMMARY="b6609d1e261fdfd936124e85ceedeb23e89ad4922072004d7a7c9855f1638f60"
FORCE="__swift_FORCE_LOAD_$_swiftCompatibility56"
OLD_SWIFT=[
 {"artifact_id":18381076084,"zip_bytes":63108,"zip_sha256":"f93719082158ea073f4425b02394309f2f42e386e36009cb5451eb535b04088f",
  "target":"obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/ConnectionCollection.o","member":"ConnectionCollection.dynamiccast.o","bytes":18832,"sha256":"1dca8022fa4cc422506c650002ff686b250fb1b8ff34865e18a88a23b8a104d0"},
 {"artifact_id":18382007538,"zip_bytes":96087,"zip_sha256":"5dac207990363f3348819c2bfa89bd046eb3fd093b264048a273b3c653aab80b",
  "target":"obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Logger.o","member":"Logger.o","bytes":40200,"sha256":"0f5b4ad89cfdc044d39252fa683b5fc225b7ced58b31ad7e8b1580e56ed19bf2"},
 {"artifact_id":18379281297,"zip_bytes":78427,"zip_sha256":"78fc46dfae5a0b8313b95bae0482af0b6af146b577c617b2ebf432eec664f1cd",
  "target":"obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Tracing+TraceScope.o","member":"TraceScope.o","bytes":10912,"sha256":"ff691ecf5751f3911bdf071c502e3e5eabeca652dfc007fda0f01c97fcf50cce"}]
def require(ok,msg):s.require(ok,msg)
def read_locked(z,name,sha,size=None):
    raw=a.read_small(z,name);require(p.sha(raw)==sha and (size is None or len(raw)==size),"runtime evidence member changed: "+name);return raw
def write_locked(path,raw):
    with pathlib.Path(path).open("xb") as f:f.write(raw)

def old_swift_abi_gate(provider,restored):
    result=[]
    for r in OLD_SWIFT:
        prior=s.checked_local(restored["stage"],r["target"])
        require(s.file_hash(prior)==(r["sha256"],r["bytes"]),"selected old Swift actual object changed")
        with provider(p.zip_record(r)) as (f,meta):
            with a.verified_zip(f,meta,p.zip_record(r)) as (z,names):
                read_locked(z,r["member"],r["sha256"],r["bytes"])
                summary=p.json_data(read_locked(z,"summary.json",SWIFT_OLD_SUMMARY))
                tool=read_locked(z,"toolchain-sha256.txt",SWIFT_COMPILER_FILE_SHA).decode().split()
                require(tool[0]==SWIFT_COMPILER and summary["source_pin"]==SWIFT_SOURCE and summary["target"]=="arm64-apple-ios15.0"
                        and summary["apple_sdk_used"] is False and summary["device_runtime_verified"] is False,
                        "selected old Swift ABI/source pin mismatch")
        defs,refs=e.nlist(prior)
        require(FORCE not in defs and FORCE in refs and all(refs[FORCE]),"actual old selected Swift force-load reference differs")
        result.append({"target":r["target"],"artifact_id":r["artifact_id"],"native_sha256":r["sha256"],
                       "swift_compiler_archive_sha256":SWIFT_COMPILER,"swift_source_pin":SWIFT_SOURCE,
                       "actual_force_load_weak_reference":True})
    return result

def admit_crt(provider,restored,root):
    prior=s.checked_local(restored["stage"],CRT_WRAPPER_TARGET)
    require(s.file_hash(prior)[0]==CRT_WRAPPER_SHA,"actual old Flutter availability wrapper changed")
    defs,_=e.nlist(prior);require("__availability_version_check" in defs,"actual old availability wrapper definition absent")
    with provider(CRT) as (f,meta):
        with a.verified_zip(f,meta,CRT) as (z,names):
            m=p.json_data(read_locked(z,"manifest.json",CRT_MANIFEST))
            require(m["status"]=="actual native compiler-rt supplementary object" and m["canonical_credit"]==0
                    and m["source_implementation_verified"] is True and m["source_modified"] is False
                    and m["source_pin"]==s.CLANG_REV and m["old_graph_artifact"]==p.GRAPH_ARTIFACT
                    and m["old_wrapper_native_sha256"]==CRT_WRAPPER_SHA and m["old_weak_reference_satisfied_by_actual_flutter_wrapper"] is True
                    and m["independent_old_exact_compiler_rebuild"] is True and m["actual_target_runtime_not_verified"] is True,
                    "actual old compiler-rt source/profile proof mismatch")
            source=read_locked(z,"evidence/os_version_check.c",m["source_sha256"])
            require(hashlib.sha1(b"blob "+str(len(source)).encode()+b"\0"+source).hexdigest()==m["source_blob"],"actual old compiler-rt source Git blob mismatch")
            raw=read_locked(z,m["raw_path"],m["raw_sha256"],m["raw_bytes"])
            require(raw[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"),"actual old CRT raw type mismatch")
            require(m["native_sha256"]==CRT_NATIVE and m["native_bytes"]==4552 and m["native_path"]=="os_version_check.ios-arm64.o",
                    "actual old CRT native identity differs")
            path=root/"old-compiler-rt-availability.o";write_locked(path,read_locked(z,m["native_path"],CRT_NATIVE,4552))
            obs=p.json_data(read_locked(z,"old-compiler-rt-stock-import-observations.json","0936d73aa842ca3c1b9ec2ad639062270d45476e44a0c1be14cbefe81862ce54"))
            wrapper=p.json_data(read_locked(z,"old-actual-wrapper-receipt.json","439a030c407d4cf68e32ae77615a8c9a700c3882cb7ee535d41262f7beb2b038"))
            require(len(obs)==13 and wrapper["receipt"]["native_sha256"]==CRT_WRAPPER_SHA,"actual old CRT wrapper/import receipt mismatch")
    d,u=e.nlist(path)
    require(set(d)==set(m["defined"])=={"___isOSVersionAtLeast","___isPlatformVersionAtLeast"}
            and all(not any(x) for x in d.values()) and all(v=="strong-definition" for v in m["defined"].values())
            and set(u)==set(m["undefined"])
            and all(all(x==(m["undefined"][n]=="weak-reference") for x in refs) for n,refs in u.items())
            and {n for n,refs in u.items() if all(refs)}=={"__availability_version_check"}
            and set(obs)==set(u)-{"__availability_version_check"},"old CRT actual nlist differs from producer evidence")
    return {"path":path,"identity":"actual-old-compiler-rt-availability-direct-object",
            "receipt":{"artifact":CRT,"manifest_sha256":CRT_MANIFEST,"native_sha256":CRT_NATIVE,"native_bytes":4552,
                       "source_pin":m["source_pin"],"source_sha256":m["source_sha256"],"source_blob":m["source_blob"],
                       "actual_defined":d,"actual_undefined":u,"old_actual_wrapper_sha256":CRT_WRAPPER_SHA,"same_pin_observations":obs,
                       "native_only_no_duplicate_archive":True,"canonical_credit":0,"device_runtime_verified":False}}

def actor_nlist(path):
    """Only exact upstream source Actor object; ARM64 LC_VERSION_MIN_IPHONEOS 7.
    No global weak/architecture/minimum relaxation."""
    raw=path.read_bytes();require(len(raw)==3032 and p.sha(raw)=="76d9afa76c8d8fe13916ea0f8cf4d49a16a75cb978f4b85fc9c7e94fd1342931","exact Actor native lock")
    magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack_from("<8I",raw)
    require((magic,cpu,typ)==(0xfeedfacf,0x0100000c,1) and 32+sz<=len(raw),"Actor native architecture/extent")
    off=32;platform=[];sym=[]
    for _ in range(ncmd):
        cmd,ln=struct.unpack_from("<II",raw,off);require(ln>=8 and off+ln<=32+sz,"Actor load command bounds")
        if cmd==0x25:platform.append(struct.unpack_from("<I",raw,off+8)[0])
        if cmd==0x2:sym.append(struct.unpack_from("<4I",raw,off+8))
        require(cmd!=0x32,"Actor expected real legacy iOS minimum command")
        off+=ln
    require(off==32+sz and platform==[0x70000] and len(sym)==1,"Actor exact upstream compatibility-min7 platform")
    so,sc,st,ss=sym[0];require(so+sc*16<=len(raw) and st+ss<=len(raw),"Actor nlist extent")
    strings=raw[st:st+ss];d={};u={}
    for i in range(sc):
        ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",raw,so+i*16)
        if not typ&1 or typ&0xe0:continue
        end=strings.find(b"\0",ix);require(end>ix,"Actor bad symbol name")
        name=strings[ix:end].decode("utf-8","strict")
        if typ&0xe==0 and val==0:u.setdefault(name,[]).append(bool(desc&0x40))
        else:d.setdefault(name,[]).append(bool(desc&0x80))
    return d,u

def admit_swift_archive(provider,restored,root,toolchain):
    pins=old_swift_abi_gate(provider,restored)
    with provider(SWIFT) as (f,meta):
        with a.verified_zip(f,meta,SWIFT) as (z,names):
            sm=p.json_data(read_locked(z,"summary.json",SWIFT_SUMMARY_SHA))
            cp=p.json_data(read_locked(z,"profile.json",SWIFT_PROFILE_SHA))
            tool=read_locked(z,"toolchain-sha256.txt",SWIFT_COMPILER_FILE_SHA).decode().split()
            require(sm["represented"]==sm["passed"]==sm["actual_archive_member_count"]==15 and sm["genuine_full_archive_candidate"] is True
                    and sm["actor_upstream_min7_profile"] is True and sm["actor_reference_strength_verified"] is True
                    and sm["canonical_original_credit"]==0 and sm["archive_sha256"]==SWIFT_ARCHIVE_SHA
                    and sm["actual_internal_resolved"]==22 and len(sm["external_unresolved_imports"])==48
                    and cp["target"]=="arm64-apple-ios15.0" and cp["swift_source"]==SWIFT_SOURCE and tool[0]==SWIFT_COMPILER,
                    "actual compatible source-built Swift56 archive proof differs")
            ap=p.json_data(read_locked(z,"Actor-public-availability-profile.json","37a2d07fc9dfe3d8b2a7017bfb16f2f62da21469051e162c9ae15c4d2f040e98"))
            ref=p.json_data(read_locked(z,"Actor-native-reference-strength.json","c915745e77c3eb2ba702671d950d9c5476ed852625c51920e2058e4ae5dd36c4"))
            require(ap["upstream_min"]=="7.0" and ref["changed_undefined"]=={name:{"prior":0,"new":64} for name in ("_os_release","_voucher_adopt")}
                    and not ref["defined_added"] and not ref["defined_removed"],"actual actor availability strength proof differs")
            archive=root/"libswiftCompatibility56-candidate.a"
            write_locked(archive,read_locked(z,archive.name,SWIFT_ARCHIVE_SHA,45520))
            with archive.open("rb") as fh:require(fh.read(8)==b"!<arch>\n","Swift compatibility archive not regular")
            ar=s.checked_tool(toolchain,"llvm-ar");listing=subprocess.run([ar,"t",str(archive)],check=True,capture_output=True,timeout=60).stdout.decode().splitlines()
            rows={x["path"].replace("/","_")+".o":x for x in sm["results"]}
            require(listing==sorted(rows) and len(set(listing))==15,"actual Swift56 archive order/member mismatch")
            all_d=set();all_u=set();active=0;members=[]
            for name in listing:
                row=rows[name];body=read_locked(z,"native/"+name,row["native_sha256"])
                require(body==subprocess.run([ar,"p",str(archive),name],check=True,capture_output=True,timeout=60).stdout,"actual Swift56 archive member readback differs")
                f=root/name;write_locked(f,body)
                is_actor=name.endswith("_Actor.cpp.o")
                if is_actor:
                    d,u=actor_nlist(f)
                    require(all(x in u and all(u[x]) for x in ("_os_release","_voucher_adopt")),"actual actor weak imports differ")
                else:d,u=e.nlist(f)
                require(row["exit"]==0 and row["native_audit"]["platform"]==2 and row["native_audit"]["minos"]==(0x70000 if is_actor else 0xf0000)
                        and set(d)==set(row["native_audit"]["defined"]) and set(u)==set(row["native_audit"]["undefined"]),"actual Swift56 member nlist/profile mismatch")
                all_d.update(d);all_u.update(u);active+=bool(d or u)
                members.append({"name":name,"path":f,"bytes":len(body),"sha256":row["native_sha256"],"actor_legacy_min7":is_actor,
                                "definitions":d,"references":u})
            require(active==10 and len(all_u&all_d)==22 and all_u-all_d==set(sm["external_unresolved_imports"])
                    and {"_Swift56ConcurrencyOverrides","_Swift56RuntimeOverrides",FORCE}<=all_d
                    and {"__s_async_hook","__swift56_hooks"}<=set(sm["real_hook_sections"]),"actual Swift56 archive symbol closure")
            require(sum(FORCE in x["definitions"] for x in members)==1 and all(
                all(x["definitions"][FORCE]) for x in members if FORCE in x["definitions"]),"actual static FORCE_LOAD not unique real weak definition")
    return {"path":archive,"identity":"actual-compatible-source-built-swiftCompatibility56-archive","members":members,
            "receipt":{"artifact":SWIFT,"archive_sha256":SWIFT_ARCHIVE_SHA,"archive_bytes":45520,
                       "summary_sha256":SWIFT_SUMMARY_SHA,"profile_sha256":SWIFT_PROFILE_SHA,
                       "old_selected_swift_abi_gate":pins,"member_count":15,"active_members":10,"intentional_empty_members":5,
                       "actual_archive_member_readback_verified":True,"external_references":sorted(all_u-all_d),
                       "natural_archive_only":True,"actual_force_load_definition_is_weak":True,"no_force_load_override":True,"canonical_credit":0,"device_runtime_verified":False}}
