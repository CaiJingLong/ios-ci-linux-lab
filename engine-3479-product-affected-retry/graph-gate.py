import pathlib,sys,hashlib,json,shlex
plan,out=map(pathlib.Path,sys.argv[1:])
targets=set(["obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformViews.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextInputPlugin.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterView.o","obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterViewController.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface_metal_impeller.o"])
rows={r['target']:r for r in json.loads((plan/'target-delta.json').read_text())};assert len(targets)==5
def collect(p):
 ret={}
 for l in p.read_text().splitlines():
  try:a=shlex.split(l)
  except ValueError:continue
  if '-o' in a and a[a.index('-o')+1] in targets:ret[a[a.index('-o')+1]]=a
 assert set(ret)==targets
 return ret
o=collect(plan/'develop/ninja-commands.txt');n=collect(plan/'product/ninja-commands.txt');assert o==n
for t,a in n.items():
 assert rows[t]['old_command_sha256']==rows[t]['new_command_sha256']
 norm=[x.replace('/home/runner/work/_temp/engine-3479-pure-linux','<WORK>') for x in a]
 assert hashlib.sha256(json.dumps(norm,separators=(',',':')).encode()).hexdigest()==rows[t]['new_command_sha256']
(out/'product-geometry-graph-identity.json').write_text(json.dumps({'actual_develop_product_driver_identity':True,'targets':n,'graph_artifact':18446345175},indent=2)+'\n')
