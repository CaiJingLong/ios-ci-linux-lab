import zipfile,sys,re,pathlib,json
p,out=map(pathlib.Path,sys.argv[1:])
want={"_CGAffineTransformMake","_CGSizeApplyAffineTransform","_CGSizeEqualToSize"}
with zipfile.ZipFile(p) as z:
 (out/"strict-members.txt").write_text("\n".join(z.namelist())+"\n")
 print("STRICT_ARCHIVE_MEMBERS",z.namelist(),flush=True)
 refs=[]
 for f in z.namelist():
  if not f.endswith((".txt",".log",".stderr")):continue
  if z.getinfo(f).file_size>20_000_000:continue
  lines=z.read(f).decode("utf-8","replace").splitlines()
  for i,l in enumerate(lines):
   if not re.search(r"undefined symbol:\s*(_CGAffineTransformMake|_CGSizeApplyAffineTransform|_CGSizeEqualToSize)\s*$",l):continue
   window=[l]
   for ll in lines[i+1:i+40]:
    if "undefined symbol:" in ll or not ll.strip():break
    window.append(ll)
   refs.append(dict(file=f,lines=window));print("ACTUAL_STRICT_GEOMETRY_REF",f,"\n".join(window),flush=True)
 (out/"strict-geometry-refs.json").write_text(json.dumps(refs,indent=2)+"\n")
 substrings=("FlutterEngine.o","FlutterView.o","FlutterPlatformViews.o","SkScalerContext_mac_ct.o","ios_surface_metal_impeller.o")
 rows=[]
 def walk(v):
  if isinstance(v,dict):
   if any(isinstance(x,str) and any(t in x for t in substrings) for k,x in v.items() if k in ("target","path","native_path","source")):
    rows.append(v);return
   for x in v.values():walk(x)
  elif isinstance(v,list):
   if len(v)>20000:return
   for x in v:walk(x)
 for f in z.namelist():
  if f.endswith(".json") and z.getinfo(f).file_size<30_000_000:
   try:walk(json.loads(z.read(f)))
   except Exception:pass
 unique={json.dumps(x,sort_keys=True):x for x in rows}
 rows=list(unique.values());(out/"actual-selected-geometry-rows.json").write_text(json.dumps(rows,indent=2)+"\n")
 for x in rows:print("SELECTED_GEOMETRY_ROW",json.dumps(x)[:10000],flush=True)

 if "selected-inputs.json" in z.namelist():
  d=json.loads(z.read("selected-inputs.json"))
  print("SELECTED_INPUTS_KEYS",list(d),flush=True)
  h="677767a1e717df743fa5f3c00a279bcfc132e478fedd931dbcd2ec01c3d39835"
  for key,value in d.items():
   if isinstance(value,dict) and h in value:
    print("SELECTED_SKIA_PROVENANCE",key,json.dumps(value[h]),flush=True)
  for row in rows:
   if not row.get("artifact"):continue
   e=row.get("evidence",{})
   print("SELECTED_COMPACT",json.dumps(dict(artifact=row.get("artifact"),target=row.get("target",e.get("target")),native_sha256=e.get("native_sha256",row.get("native_sha256")),raw_sha256=e.get("original_sha256",row.get("raw_sha256")),native_path=e.get("native_path"),raw_path=e.get("original_path"),status=e.get("status"),source_change=e.get("source_change"),profile=e.get("profile"))),flush=True)
