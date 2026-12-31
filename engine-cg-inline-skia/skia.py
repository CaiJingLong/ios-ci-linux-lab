import pathlib,sys,json,shutil,subprocess,re
from cg_hook import run,sha,macho,sym,patch,fixture
work,build,tools,sdk,out=map(pathlib.Path,sys.argv[1:])
target="obj/flutter/third_party/skia/src/ports/fontmgr_mac_ct.SkScalerContext_mac_ct.o"
name=pathlib.Path(target).name;old=work/"old";prev=next(r for r in json.loads((old/"native-object-manifest.json").read_text()) if r["target"]==target)
assert prev["native_sha256"]=="677767a1e717df743fa5f3c00a279bcfc132e478fedd931dbcd2ec01c3d39835"
assert sha(old/"native"/name)==prev["native_sha256"] and sha(old/"original"/name)==prev["original_sha256"]
historical=prev["command"];prefix=historical[0].split("/source/engine/src/")[0]
cmd=[x.replace(prefix,str(work)) for x in historical];assert [x.replace(str(work),prefix) for x in cmd]==historical
assert pathlib.Path(cmd[0])==tools/"clang++" and cmd[cmd.index("-target")+1]=="arm64-apple-ios15.0"
assert (build/cmd[cmd.index("-isysroot")+1]).resolve()==sdk.resolve()
source=(build/cmd[cmd.index("-c")+1]).resolve()
assert subprocess.check_output(["git","hash-object",str(source)],text=True).strip()=="a54c45b00e1137a5f53be1db36e7e93a212300e1"
assert sha(source)==prev["source_sha256"]
driver=subprocess.run(cmd+["-###"],cwd=build,text=True,capture_output=True,check=True,timeout=30)
(out/"actual-prior-driver-proof.txt").write_text(driver.stdout+driver.stderr)
assert 'arm64-apple-ios15.0.0' in driver.stderr
def compile_actual(label):
 dest=build/target;dest.parent.mkdir(parents=True,exist_ok=True)
 q=subprocess.run(cmd,cwd=build,capture_output=True,text=True,timeout=180)
 (out/(label+".compile.log")).write_text(q.stdout+q.stderr)
 if q.returncode:raise RuntimeError(q.stdout+q.stderr)
 raw=out/(label+"-raw")/target;native=out/(label+"-native")/target
 raw.parent.mkdir(parents=True,exist_ok=True);native.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,raw)
 if raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
  ll=work/(label+".ll")
  run([tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",raw,"-o",ll])
  txt=ll.read_text();assert 'target triple = "arm64-apple-ios15.0.0"' in txt
  (out/(label+".geometry-ir.txt")).write_text("\n".join(l for l in txt.splitlines() if re.search(r"CTFontGetAdvancesForGlyphs|CGAffineTransformMake\(|CGSizeApplyAffineTransform\(",l))+"\n")
  ll.unlink()
  run([tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",raw,"-o",native])
 else:shutil.copyfile(raw,native)
 macho(native)
 return raw,native
control_raw,control_native=compile_actual("control")
assert sha(control_raw)==prev["original_sha256"] and sha(control_native)==prev["native_sha256"],(sha(control_raw),sha(control_native),prev)
print("SKIA_EXACT_PRIOR_CONTROL_BYTE_IDENTICAL",sha(control_raw),sha(control_native),flush=True)
functions=["CGAffineTransformMake","CGSizeApplyAffineTransform"];bodies=patch(sdk,out,functions)
fixture(tools,sdk,out,bodies)
raw,native=compile_actual("corrected")
assert sha(source)==prev["source_sha256"]
expected={"_"+f for f in functions}
def delta(a,b,label):
 au,at=sym(tools,a,"--undefined-only");bu,bt=sym(tools,b,"--undefined-only")
 (out/(label+".before.imports.txt")).write_text(at);(out/(label+".after.imports.txt")).write_text(bt)
 assert au-bu==expected and not bu-au,(label,sorted(au-bu),sorted(bu-au))
 def defined(p):
  return {l.split()[0] for l in subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(p)],text=True).splitlines() if l.split()}
 ad=defined(a);bd=defined(b);assert ad==bd,(label,sorted(ad-bd),sorted(bd-ad))
 assert not expected&bd
 aa,_=sym(tools,a,"--defined-only");bb,_=sym(tools,b,"--defined-only")
 return dict(removed=sorted(au-bu),added=sorted(bu-au),external_defined_count=len(ad),external_defined_unchanged=True,local_defined_removed=sorted(aa-bb),local_defined_added=sorted(bb-aa))
nd=delta(control_native,native,"native");rd=delta(control_raw,raw,"raw")
dis=subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--disassemble","--symbolize-operands",str(native)],text=True,timeout=90)
lines=dis.splitlines();found=[i for i,l in enumerate(lines) if "SkScalerContext_Mac15generateMetrics" in l and l.strip().endswith(":")]
assert found,"actual Skia metrics label unavailable"
i=found[0];j=i+1
while j<len(lines) and re.match(r"^\s*[0-9a-fA-F]+:",lines[j]):j+=1
window="\n".join(lines[i:j])+"\n";assert len(window.splitlines())>20
(out/"corrected-actual-skia-metrics.disassembly.txt").write_text(window)
assert re.search(r"\bfmul(?:\.2d)?\b",window) and re.search(r"\b(?:fmla(?:\.2d)?|fmadd)\b",window),window[:12000]
m=dict(lane="skia",target=target,status="verified-actual-source-local-geometry-overlay",engine="95122026668d749d712dbdb069255e7385e5029f",skia_source_commit="0e5d8d1be81b22f5529a41cf4810dd89b63527ba",upstream_source_git_blob="a54c45b00e1137a5f53be1db36e7e93a212300e1",source_body_sha256=sha(source),source_change_vs_prior="none",previous_profile="actual original Skia source prior proof-restoration profile with exact public compatibility header and prior SkCFObject nullptr transitive header port; native-only selected",prior_source_artifact=18244525636,prior_selected_pool_artifact=18291800125,official_geometry_evidence_artifact=18328477285,official_geometry_evidence_zip_sha256="84f48ef7829ff8902a26d68f1b7fe647bb6c556c4fa4ff1b8329748c5c9855f2",historical_driver_unchanged_vs_prior=True,control_raw_sha256=sha(control_raw),control_native_sha256=sha(control_native),old_raw_sha256=prev["original_sha256"],old_native_sha256=prev["native_sha256"],native_symbol_delta=nd,raw_symbol_delta=rd,original_path=str(raw.relative_to(out)),native_path=str(native.relative_to(out)),original_sha256=sha(raw),native_sha256=sha(native),geometry_local_functions=functions,mach_o=dict(arch="ARM64",platform=2,minimum="15.0.0"),canonical_new_target_count=0,scope="Source-backed local inline pure geometry arithmetic only, no system provider/SDK/runtime.")
(out/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
print("VERIFIED_ACTUAL_GEOMETRY_OVERLAY",json.dumps(m),flush=True)
shutil.rmtree(out/"control-raw");shutil.rmtree(out/"control-native")
