import hashlib,json,os,pathlib,subprocess,sys,zipfile
root,out,tools_dir,host=sys.argv[1:]
root,out,tools=map(pathlib.Path,(root,out,tools_dir))
manifest=json.loads((root/"runtime-unwind-level1/input-manifest.json").read_text())
expected={"__Unwind_"+n for n in ("DeleteException","GetIP","GetLanguageSpecificData","GetRegionStart","RaiseException","Resume","SetGR","SetIP")}
def download(a,name):
    id,sha=a
    p=pathlib.Path(name+".zip")
    subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2","--max-time","180","-H","@-",f"https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{id}/zip","-o",str(p)],input=("Authorization: Bearer "+os.environ["GH_TOKEN"]+"\n").encode(),check=True)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    print("VERIFIED_INPUT",name,id,sha,flush=True)
    return zipfile.ZipFile(p)
with download(manifest["normal"][host],"normal") as z:
    data=z.read("renderer-normal.undefined.txt")
    actual=set(data.decode().splitlines())
    assert expected<=actual
    (out/"normal-actual-unresolved.txt").write_bytes(data)
    (out/"normal-actual-unwind-symbols.txt").write_text("\n".join(sorted(expected))+"\n")
    print("NORMAL_RENDERER_8_UNWIND_SYMBOLS_VERIFIED",len(actual),flush=True)
    print(sorted(expected),flush=True)
with download(manifest["dart"],"dart-native") as z:
    lines=z.read("native-external-definitions.txt").decode().splitlines()
    matches=expected & set(lines)
    assert not matches,matches
    print("DART_534_NATIVE_NO_EXPECTED_UNWIND_DEFINITIONS",flush=True)
for row in manifest["runtime"]:
    with download(row[host],row["name"]) as z:
        name=row["archive"]; p=pathlib.Path(name); p.write_bytes(z.read(name))
        if row["name"]=="crt4": sha=row["archive_sha"]
        else: sha=json.loads(z.read("runtime-strict-comparison.json"))["archive_sha256"]
        assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
        names=subprocess.check_output([str(tools/"llvm-ar"),"t",str(p)],text=True).splitlines()
        assert len(names)==row["count"]
        defs=subprocess.check_output([str(tools/"llvm-nm"),"--defined-only","--extern-only","--format=posix",str(p)],text=True)
        syms={line.split()[0] for line in defs.splitlines() if line.strip()}
        assert not expected & syms,expected & syms
        print("RUNTIME_NO_EXPECTED_UNWIND_DEFINITIONS",row["name"],len(names),sha,flush=True)
