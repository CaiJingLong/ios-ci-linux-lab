import pathlib,sys,json,os,shutil,subprocess,re
from cg_hook import sha,sym,macho
out=pathlib.Path(os.environ["CG_RESULT_DIR"]);prior=pathlib.Path(sys.argv[1]);lane=os.environ["CG_LANE"]
control=json.loads((out/"control.json").read_text());e=control["expected"];target=e["target"]
row=next(x for x in json.loads((prior/"manifest.json").read_text())["objects"] if x["target"]==target)
assert row.get("status") in ("verified-exact-source-native","verified-flutter-engine-port-profile-native")
tools=pathlib.Path(row["command"][0]).parent
assert row["command"]==control["actual_prior_driver"] and row["source_sha256"]==control["source_sha256_before_and_after"]
raw=out/"corrected-raw"/target;native=out/"corrected-native"/target
for member,dest,key in ((row["original_path"],raw,"original_sha256"),(row["native_path"],native,"native_sha256")):
 dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(prior/member,dest);assert sha(dest)==row[key]
macho(native)
expected_removed={"_"+n for n in e["functions"]}
def delta(a,b,label):
 au,at=sym(tools,a,"--undefined-only");bu,bt=sym(tools,b,"--undefined-only")
 (out/(label+".before.imports.txt")).write_text(at);(out/(label+".after.imports.txt")).write_text(bt)
 assert expected_removed<=au and not expected_removed&bu,(label,expected_removed,au,bu)
 assert au-bu==expected_removed and not bu-au,(label,sorted(au-bu),sorted(bu-au))
 def externally_defined(p):
  return {l.split()[0] for l in subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(p)],text=True).splitlines() if l.split()}
 ad=externally_defined(a);bd=externally_defined(b);assert ad==bd,(label,sorted(ad-bd),sorted(bd-ad))
 assert not any(n in bd for n in expected_removed)
 all_a,_=sym(tools,a,"--defined-only");all_b,_=sym(tools,b,"--defined-only")
 return dict(removed=sorted(au-bu),added=sorted(bu-au),external_defined_count=len(ad),external_defined_unchanged=True,local_defined_removed=sorted(all_a-all_b),local_defined_added=sorted(all_b-all_a))
nd=delta(out/"control.native.o",native,"native");rd=delta(out/"control.raw.o",raw,"raw")
dis=subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--disassemble","--symbolize-operands",str(native)],text=True,timeout=90)
name={"view":"-[FlutterView setIntrinsicContentSize:]","platform":"-[FlutterClippingMaskView affineWithMatrix:]","engine":"-[FlutterEngine updateDisplays]","metal":"GetCAMetalLayer"}[lane]
# Capture actual selected method body (symbols may appear as labels or
# commented branch targets; first exact full label).
lines=dis.splitlines();hits=[i for i,l in enumerate(lines) if l.strip().endswith(name+":")]
if not hits: hits=[i for i,l in enumerate(lines) if name in l and l.strip().endswith(":")]
assert hits,(name,"actual method label missing")
i=hits[0];j=i+1
while j<len(lines) and re.match(r"^\s*[0-9a-fA-F]+:",lines[j]):j+=1
window="\n".join(lines[i:j])+"\n"
assert len(window.splitlines())>=4,(name,window)
(out/"corrected-actual-method.disassembly.txt").write_text(window)
if lane=="platform":
 assert "ret" in window and re.search(r"\b(?:str|stp)\b",window)
else:
 assert re.search(r"\b(?:fcmp|fccmp|fcmeq|fcmpe)\b",window),window
m={"lane":lane,"target":target,"status":"verified-actual-source-local-geometry-overlay","engine":"95122026668d749d712dbdb069255e7385e5029f","official_geometry_evidence_artifact":18328477285,"official_geometry_evidence_zip_sha256":"84f48ef7829ff8902a26d68f1b7fe647bb6c556c4fa4ff1b8329748c5c9855f2","upstream_source_git_blob":row["upstream_source_git_blob"],"source_body_sha256":row["source_sha256"],"source_change_vs_prior":"none","previous_profile":row["profile"],"prior_source_change":row["source_change"],"historical_driver_unchanged_vs_prior":True,"control_raw_sha256":control["control_raw_sha256"],"control_native_sha256":control["control_native_sha256"],"old_raw_sha256":e["old_raw_sha256"],"old_native_sha256":e["old_native_sha256"],"native_symbol_delta":nd,"raw_symbol_delta":rd,"original_path":str(raw.relative_to(out)),"native_path":str(native.relative_to(out)),"original_sha256":sha(raw),"native_sha256":sha(native),"geometry_local_functions":e["functions"],"mach_o":{"arch":"ARM64","platform":2,"minimum":"15.0.0"},"canonical_new_target_count":0,"scope":"Source-backed local inline pure geometric arithmetic; no external system provider, no Apple SDK or physical runtime, same actual prior source profile."}
(out/"manifest.json").write_text(json.dumps(m,indent=2)+"\n")
print("VERIFIED_ACTUAL_GEOMETRY_OVERLAY",json.dumps(m),flush=True)
(out/"control.raw.o").unlink();(out/"control.native.o").unlink()
