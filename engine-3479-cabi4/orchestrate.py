#!/usr/bin/env python3
"""Replay the four exact public-source producer setups; change only the last compile step."""
import os, pathlib, subprocess, sys, hashlib, difflib, shutil, re
root=pathlib.Path(os.environ["GITHUB_WORKSPACE"])
tmp=pathlib.Path(os.environ["RUNNER_TEMP"])
cache=tmp/"cabi4-cache"
cache.mkdir(exist_ok=True)
shutil.copy(root/"engine-3479-cabi4/repair.py",cache/"repair.py")
out=root/"lab-output/engine-3479-cabi4"
out.mkdir(parents=True,exist_ok=True)
recipe=tmp/"cabi4-recipes"
recipe.mkdir()
subprocess.run(["git","init","-q",str(recipe)],check=True)
def git(*args):
    return subprocess.check_output(["git","-C",str(recipe),*args],text=True).strip()
git("remote","add","origin","https://github.com/CaiJingLong/ios-ci-linux-lab.git")
groups=[
("boringssl","ee4ddec90ba286758da8fd99c40adb30ccf5ecec","engine-3479-boringssl-rwlock-retry","52de4f82957deaf0d23ca18605429ea1b0df0ea3"),
("perfetto","c74ea09198becd19e79748d02bb48607061eaa6f","engine-3479-dart-perfetto39","2c03178c66584d835b6acdf7c260c40fc09eef6f"),
("dart-io","1d1d65c7fe10a247b7902a361321fc055150bb6d","engine-3479-dart-io-residual8","a85c28667236cf560ff8a6c3db877089cc5b13bf"),
("libcxx","c877a31eb34678e1ec9056ac74eb6f1613cb1d01","engine-3479-libcxx-operations-open","08529a308b0bbfd89bcf61bc60bfbd11fa5a5e95")]
failures=[]
for group,commit,folder,blob in groups:
    print("START",group,commit,flush=True)
    git("fetch","--depth=1","--filter=blob:none","origin",commit)
    git("checkout","--detach","-f",commit)
    assert git("rev-parse","HEAD")==commit
    old=recipe/folder/"build.sh"
    assert git("hash-object",str(old))==blob
    initial=old.read_text()
    data=initial
    edits=[
    ('curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"','cp "$ABI_REPAIR_CACHE/isim.tar.gz" "$work/isim.tar.gz"'),
    ('curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"','cp "$ABI_REPAIR_CACHE/clang.zip" "$work/clang.zip"'),
    ('"$root/'+folder+'/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"', '"$ABI_REPAIR_COMPILER" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out" "$ABI_REPAIR_GROUP"')]
    for a,b in edits:
        assert data.count(a)==1,(group,a)
        data=data.replace(a,b,1)
    patch=cache/(group+".build.sh")
    patch.write_text(data)
    work=tmp/"engine-3479-pure-linux"
    # Only this job's ephemeral source/build checkout; never remote artifacts.
    if work.exists():shutil.rmtree(work)
    env=os.environ.copy()
    env.update(GITHUB_WORKSPACE=str(recipe),ABI_REPAIR_GROUP=group,ABI_REPAIR_CACHE=str(cache),ABI_REPAIR_COMPILER=str(cache/"repair.py"))
    env.pop("GH_TOKEN",None)
    env.pop("GITHUB_TOKEN",None)
    result=subprocess.run(["bash",str(patch)],env=env,cwd=recipe)
    src=recipe/"lab-output"/folder
    dst=out/group
    if src.exists():shutil.move(src,dst)
    else:dst.mkdir()
    (dst/"exit_status.txt").write_text(str(result.returncode)+"\n")
    (dst/"producer-setup.patch").write_text("".join(difflib.unified_diff(initial.splitlines(True),data.splitlines(True),fromfile=commit+":"+folder+"/build.sh",tofile="isolated replay")))
    (dst/"producer-setup-original-blob.txt").write_text(blob+"\n")
    if result.returncode!=0 or not (dst/"abi-repair-provenance.json").exists():failures.append(group)
    print("END",group,result.returncode,flush=True)
print("FAILED_GROUPS",failures,flush=True)
sys.exit(bool(failures))
