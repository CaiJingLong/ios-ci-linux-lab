import pathlib,sys,struct,hashlib,json,subprocess,zlib
work,out,tools=map(pathlib.Path,sys.argv[1:])
candidates=[p for p in work.rglob("SDL3") if p.is_file() and p.parent.name=="SDL3.framework" and "ios-arm64" in p.parts]
assert len(candidates)==1,candidates
p=candidates[0];b=p.read_bytes()
assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from("<I",b,12)[0]==6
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
names={"_AXAnimatedImagesEnabled","_AXAnimatedImagesEnabledDidChangeNotification","_AXPrefersNonBlinkingTextInsertionIndicator","_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification","_CAFrameRateRangeMake","_CGPointEqualToPoint","_OBJC_CLASS_$_UIWindowSceneGeometryPreferencesIOS","___isPlatformVersionAtLeast","___objc_personality_v0","__os_log_impl","__os_log_error_impl","__availability_version_check"}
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
# Independently persist only metadata (no binary or any Apple SDK content).
for name,args in [("llvm-nm-undefined.txt",["llvm-nm","-m","--undefined-only"]),("llvm-dylibs-used.txt",["llvm-objdump","--macho","--dylibs-used"]),("llvm-chain-fixups.txt",["llvm-objdump","--macho","--chained-fixups"])]:
    r=subprocess.run([str(tools/args[0]),*args[1:],str(p)],capture_output=True,text=True)
    (out/name).write_text(r.stdout+r.stderr)
actual={s:v for s,v in observations.items() if v}
m={"project":"libsdl-org/SDL","source_release":"release-3.4.22","source_commit":"4efb4a0d95e8187a77f2574d197e6843e483c5bf","source_file_blob":"e9b48c2e0110d4d8aada968d80ad44935875e21c","official_release_asset_url":"https://github.com/libsdl-org/SDL/releases/download/release-3.4.22/SDL3-3.4.22.dmg","official_release_asset_sha256":"9f5e89a9280b25ed82fc74f647d56fc75e5aac10da3e79851db43c9725365231","binary_path":str(p.relative_to(work)),"binary_sha256":hashlib.sha256(b).hexdigest(),"mach_o":{"cpu":"arm64","platform":2,"minimum_hex":hex(versions[0][1])},"observed_imports":actual,"unobserved":sorted(names-set(actual)),"loaded_libraries":libs,"scope":"Genuine independent public SDL release import evidence, not Flutter same-pin and not Apple SDK export table; no runtime execution or redistribution."}
(out/"independent-ios-import-evidence.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n")
print("INDEPENDENT_SDL_IOS_IMPORTS",json.dumps(m),flush=True)
