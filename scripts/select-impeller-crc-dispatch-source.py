#!/usr/bin/env python3
"""Select exactly the genuine preprocessed CRC definitions under pinned GN flags."""
import hashlib,json,pathlib,re,shlex,subprocess,sys,tempfile
build,tools,out,mixed,active,numeric,cord,tail,crc=map(pathlib.Path,sys.argv[1:10])
build=build.resolve();tools=tools.absolute();out=out.resolve()
targets=(out/"crc-candidate-targets.txt").read_text().splitlines()
assert len(targets)==1 and all(t.startswith("obj/third_party/abseil-cpp/absl/crc/internal/") for t in targets)
archives=[(mixed/"libimpeller_abseil_transitive_mixed_diagnostic.a",107),(active/"libFlutterLibcxxCompatibleIOS70.a",70),(numeric/"libImpellerAbseilNumericStage.a",6),(cord/"libImpellerAbseilCordStage.a",4),(tail/"libImpellerAbseilCordTailStage.a",4),(crc/"libImpellerAbseilCrcStage.a",2)]
wanted="__ZN4absl12crc_internal36TryNewCRC32AcceleratedX86ARMCombinedEv"
checked=0
for a,n in archives:
    members=subprocess.check_output([str(tools/"llvm-ar"),"t",str(a)],text=True).splitlines()
    assert len(members)==n and len(set(members))==n
    raw=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only",str(a)],text=True)
    assert not any(line.split() and line.split()[-1]==wanted for line in raw.splitlines()),a
    checked+=n
assert checked==193
print("EXISTING_193_ARCHIVE_DEFINITION_MATCHES",0,flush=True)
rows=[];selected=[]
with tempfile.TemporaryDirectory() as d:
    tmp=pathlib.Path(d)
    for target in targets:
        exact=[]
        for line in subprocess.check_output(["ninja","-C",str(build),"-t","commands",target],text=True).splitlines():
            try:argv=shlex.split(line)
            except ValueError:continue
            if not argv or "-c" not in argv or "-o" not in argv:continue
            if pathlib.Path(argv[0]).absolute() not in (tools/"clang",tools/"clang++"):continue
            if (build/argv[argv.index("-o")+1]).resolve()==(build/target).resolve():exact.append(argv)
        assert len(exact)==1,(target,len(exact))
        ref=exact[0];assert ref[ref.index("-target")+1]=="arm64-apple-ios15.0"
        source=(build/ref[ref.index("-c")+1]).resolve()
        assert source.name=="crc_x86_arm_combined.cc"
        outp=tmp/(source.stem+".ii")
        cmd=ref.copy()
        cmd[cmd.index("-c")]="-E"
        cmd[cmd.index("-o")+1]=str(outp)
        for flag in ("-MF","-MT","-MQ"):
            if flag in cmd:
                i=cmd.index(flag);del cmd[i:i+2]
        cmd=[x for x in cmd if x not in ("-MD","-MMD","-MP")]
        subprocess.run(cmd,cwd=build,check=True)
        text=outp.read_text()
        matches=list(re.finditer(r"CRCImpl\s*\*\s*TryNewCRC32AcceleratedX86ARMCombined\s*\(\s*\)\s*\{",text))
        assert len(matches)==1,matches
        excerpt=text[matches[0].start():matches[0].end()+500]
        fallback=bool(re.match(r"\s*return\s+nullptr\s*;\s*\}",text[matches[0].end():]))
        rows.append({"target":target,"source":str(source),"source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"preprocessed_sha256":hashlib.sha256(outp.read_bytes()).hexdigest(),"preprocess_command":cmd,"defines_actual_dispatch":True,"original_nullptr_branch":fallback,"definition_excerpt":excerpt})
        print("CRC_DISPATCH_ACTUAL_PREPROCESSED_DEFINITION",target,"ORIGINAL_NULLPTR_BRANCH",fallback,excerpt[:180],flush=True)
        selected.append(target)
        (out/"crc-source-selection.json").write_text(json.dumps(rows,indent=2)+"\n")
assert len(rows)==len(selected)==1 and rows[0]["defines_actual_dispatch"]
(out/"metal-device-targets.txt").write_text("\n".join(selected)+"\n")
