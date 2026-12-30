#!/usr/bin/env python3
"""Select exactly the genuine preprocessed CRC definitions under pinned GN flags."""
import hashlib,json,pathlib,re,shlex,subprocess,sys,tempfile
build,tools,out=map(pathlib.Path,sys.argv[1:4])
build=build.resolve();tools=tools.absolute();out=out.resolve()
targets=(out/"crc-candidate-targets.txt").read_text().splitlines()
assert len(targets)==3 and all(t.startswith("obj/third_party/abseil-cpp/absl/crc/internal/") for t in targets)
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
        assert source.name in ("crc.cc","crc_memcpy_fallback.cc","crc_memcpy_x86_arm_combined.cc")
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
        crc=bool(re.search(r"CRC\s*\*\s*CRC::Crc32c\s*\(\s*\)\s*\{",text))
        memcpy=bool(re.search(r"CrcMemcpy::ArchSpecificEngines\s+CrcMemcpy::GetArchSpecificEngines\s*\(\s*\)\s*\{",text))
        rows.append({"target":target,"source":str(source),"source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"preprocessed_sha256":hashlib.sha256(outp.read_bytes()).hexdigest(),"preprocess_command":cmd,"defines_crc":crc,"defines_crc_memcpy":memcpy})
        print("CRC_ACTUAL_PREPROCESSED_DEFINITION",target,crc,memcpy,flush=True)
        if crc or memcpy:selected.append(target)
        (out/"crc-source-selection.json").write_text(json.dumps(rows,indent=2)+"\n")
assert sum(r["defines_crc"] for r in rows)==1 and sum(r["defines_crc_memcpy"] for r in rows)==1,rows
assert len(selected)==2
(out/"metal-device-targets.txt").write_text("\n".join(selected)+"\n")
