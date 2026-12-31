"""Local inline compatibility for three measured pure geometry operations.
Source bodies from unchanged Apache-2.0 isim v0.36.0, corroborated by public
Apple API contracts and actual same-pin Flutter release machine code.
No external symbol provider, Apple SDK or proprietary implementation.
"""
import hashlib,json,os,pathlib,re,shutil,struct,subprocess,urllib.request,zipfile
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,**kw):return subprocess.run([str(x) for x in args],check=True,timeout=180,**kw)
def sym(tools,p,flag):
 s=subprocess.check_output([str(tools/"llvm-nm"),flag,"--format=posix",str(p)],text=True,timeout=60)
 return {l.split()[0] for l in s.splitlines() if l.split()},s
def macho(p):
 b=p.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
 n,sz=struct.unpack_from("<II",b,16);off=32;v=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=32+sz
  if c==0x32:v.append(struct.unpack_from("<II",b,off+8))
  off+=s
 assert off==32+sz and v==[(2,0xf0000)],v
def pins(out):
 d=out/"public-source";d.mkdir(exist_ok=True)
 for remote,blob,name in [
 ("isim/frameworks/CoreGraphics/CoreGraphics.c","435274da41a1a4f3dd2bdd6a1ee5f7d36ddf65c2","CoreGraphics.c"),
 ("isim/sdk-src/Frameworks/CoreGraphics/CGAffineTransform.h","2e4c3c92a3d017f6b760cffb06535ea7e2ea8e39","CGAffineTransform.h"),
 ("isim/sdk-src/Frameworks/CoreGraphics/CGGeometry.h","c2c391504c93912b4795fda86c9eb69998b2102b","CGGeometry.h"),
 ("LICENSE","d645695673349e3947e8e5ae42332d0ac3164cd7","ISIM-LICENSE")]:
  p=d/name;url="https://raw.githubusercontent.com/kolabs-dev/isim/v0.36.0/"+remote
  p.write_bytes(urllib.request.urlopen(url,timeout=60).read())
  assert subprocess.check_output(["git","hash-object",str(p)],text=True).strip()==blob,(name,blob)
 return d
def patch(sdk,out,functions):
 import difflib
 d=pins(out);src=(d/"CoreGraphics.c").read_text()
 headers=sdk/"System/Library/Frameworks/CoreGraphics.framework/Headers"
 bodies={}
 for name,fun in (("CGGeometry.h","CGSizeEqualToSize"),("CGAffineTransform.h","CGAffineTransformMake"),("CGAffineTransform.h","CGSizeApplyAffineTransform")):
  if fun not in functions:continue
  header=headers/name
  previous=header.read_text()
  declared=re.findall(r"(?m)^CG_EXTERN\s+[^;\n]+\b"+fun+r"\([^;\n]+\);$",previous)
  original_decl=re.findall(r"(?m)^CG_EXTERN\s+[^;\n]+\b"+fun+r"\([^;\n]+\);$",(d/name).read_text())
  assert len(declared)==1 and declared==original_decl,(fun,declared,original_decl)
  impl=re.findall(r"(?m)^(?:CGAffineTransform|CGSize|bool) "+fun+r"\([^\n]+\) \{[^\n]+\}$",src)
  assert len(impl)==1,(fun,impl)
  bodies[fun]=impl[0]
  # Retain exact source body; only use local inline storage, no provider.
  repl="// Local inline compatibility; source: isim v0.36.0 CoreGraphics.c (Apache-2.0).\nCG_INLINE "+impl[0]
  new=previous.replace(declared[0],repl,1);header.write_text(new)
  (out/(fun+".patch")).write_text("".join(difflib.unified_diff(previous.splitlines(True),new.splitlines(True),fromfile=name,tofile=name)))
 (out/"inline-bodies.json").write_text(json.dumps(bodies,indent=2)+"\n")
 return bodies
def fixture(tools,sdk,out,bodies):
 decl=[];calls=[]
 if "CGSizeEqualToSize" in bodies:
  decl.append("bool eq_probe(CGSize a,CGSize b){return CGSizeEqualToSize(a,b);}")
  calls.append("""assert(eq_probe((CGSize){0.,-0.},(CGSize){-0.,0.}));assert(!eq_probe((CGSize){NAN,1},(CGSize){NAN,1}));assert(!eq_probe((CGSize){1,2},(CGSize){1,3}));assert(!eq_probe((CGSize){1,2},(CGSize){3,2}));assert(eq_probe((CGSize){INFINITY,-INFINITY},(CGSize){INFINITY,-INFINITY}));assert(eq_probe((CGSize){-3.5,2.25},(CGSize){-3.5,2.25}));""")
 if "CGAffineTransformMake" in bodies:
  decl.append("CGAffineTransform make_probe(CGFloat a,CGFloat b,CGFloat c,CGFloat d,CGFloat tx,CGFloat ty){return CGAffineTransformMake(a,b,c,d,tx,ty);}")
  calls.append("""CGAffineTransform m=make_probe(-2,3,4,-5,6,-0.);assert(m.a==-2&&m.b==3&&m.c==4&&m.d==-5&&m.tx==6&&signbit(m.ty));m=make_probe(NAN,INFINITY,-INFINITY,0.,-0.,NAN);assert(isnan(m.a)&&isinf(m.b)&&isinf(m.c)&&signbit(m.c)&&!signbit(m.d)&&signbit(m.tx)&&isnan(m.ty));""")
 if "CGSizeApplyAffineTransform" in bodies:
  decl.append("CGSize size_probe(CGSize s,CGAffineTransform t){return CGSizeApplyAffineTransform(s,t);}")
  calls.append("""CGSize z=size_probe((CGSize){2,3},(CGAffineTransform){1,0,0,1,NAN,INFINITY});assert(z.width==2&&z.height==3);
z=size_probe((CGSize){2,3},(CGAffineTransform){0,1,-1,0,100,-200});assert(z.width==-3&&z.height==2);
z=size_probe((CGSize){-2,3},(CGAffineTransform){2,4,5,7,1000,2000});assert(z.width==11&&z.height==13);
z=size_probe((CGSize){0,0},(CGAffineTransform){1,2,3,4,NAN,NAN});assert(z.width==0&&z.height==0);
z=size_probe((CGSize){NAN,1},(CGAffineTransform){1,2,3,4,0,0});assert(isnan(z.width)&&isnan(z.height));
for(int w=-5;w<=5;w++)for(int h=-5;h<=5;h++)for(int a=-3;a<=3;a++)for(int b=-3;b<=3;b++){z=size_probe((CGSize){w,h},(CGAffineTransform){a,b,2,-4,999,-999});assert(z.width==(double)(w*a+h*2)&&z.height==(double)(w*b-h*4));}""")
 # Native device uses actual compatibility declarations/types; no substitutes.
 df=out/"device-fixture.cpp"
 df.write_text("#include <CoreGraphics/CGAffineTransform.h>\n#include <stddef.h>\nstatic_assert(sizeof(CGFloat)==8 && sizeof(CGSize)==16 && sizeof(CGAffineTransform)==48);\nstatic_assert(offsetof(CGSize,height)==8 && offsetof(CGAffineTransform,tx)==32 && offsetof(CGAffineTransform,ty)==40);\n"+"\n".join(decl)+"\n")
 obj=df.with_suffix(".o")
 run([tools/"clang++","-target","arm64-apple-ios15.0","-isysroot",sdk,"-nostdinc++","-std=c++20","-O2","-fno-stack-protector","-c",df,"-o",obj])
 macho(obj)
 imp,it=sym(tools,obj,"--undefined-only");(out/"device-fixture.imports.txt").write_text(it)
 assert not any(name in a for a in imp for name in bodies),imp
 defs,dt=sym(tools,obj,"--defined-only");assert not any(name in a for a in defs for name in bodies),defs
 dis=subprocess.check_output([str(tools/"llvm-objdump"),"--macho","--disassemble",str(obj)],text=True)
 (out/"device-fixture.disassembly.txt").write_text(dis)
 # Host tests invoke the exact extracted local source bodies, not Apple runtime.
 hf=out/"host-fixture.c"
 hf.write_text("#include <stdbool.h>\n#include <math.h>\n#include <assert.h>\n#include <stdio.h>\ntypedef double CGFloat;typedef struct {CGFloat width,height;} CGSize;typedef struct {CGFloat a,b,c,d,tx,ty;} CGAffineTransform;static inline CGSize CGSizeMake(CGFloat w,CGFloat h){return (CGSize){w,h};}\n"+"\n".join("static inline "+v for v in bodies.values())+"\n"+"\n".join(decl)+"\nint main(void){\n"+"\n".join(calls)+'\n puts("GEOMETRY_HOST_EDGE_TESTS_PASS");return 0;}\n')
 binary=out/"host-fixture-test"
 run(["cc","-std=c11","-O2","-fno-fast-math",hf,"-lm","-o",binary])
 output=subprocess.check_output([str(binary)],text=True);assert "GEOMETRY_HOST_EDGE_TESTS_PASS" in output
 (out/"host-fixture.log").write_text(output);binary.unlink()
 print(output.strip(),flush=True)
def before(cmd,build,tools,work,target):
 out=pathlib.Path(os.environ["CG_RESULT_DIR"]);out.mkdir(parents=True,exist_ok=True)
 lane=os.environ["CG_LANE"]
 expected=json.loads(os.environ["CG_EXPECTED"])
 assert target==expected["target"]
 old=pathlib.Path(os.environ["CG_OLD_ZIP"])
 sdk=(build/cmd[cmd.index("-isysroot")+1]).resolve()
 source=(build/cmd[cmd.index("-c")+1]).resolve();source_sha=sha(source)
 # Rebuild the actual selected prior raw/native before changing any CG header.
 run(cmd,cwd=build)
 dest=(build/target).resolve();raw=out/"control.raw.o";shutil.copyfile(dest,raw)
 native=out/"control.native.o"
 if raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
  run([tools/"clang","-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",raw,"-o",native])
 else:shutil.copyfile(raw,native)
 macho(native)
 assert sha(raw)==expected["old_raw_sha256"] and sha(native)==expected["old_native_sha256"],(sha(raw),sha(native),expected)
 with zipfile.ZipFile(old) as z:
  assert hashlib.sha256(z.read("exact-source-raw/"+target)).hexdigest()==sha(raw)
  assert hashlib.sha256(z.read("exact-source-native/"+target)).hexdigest()==sha(native)
 print("BYTE_IDENTICAL_HISTORICAL_CONTROL",lane,sha(raw),sha(native),flush=True)
 functions=expected["functions"];bodies=patch(sdk,out,functions)
 fixture(tools,sdk,out,bodies)
 assert sha(source)==source_sha
 (out/"control.json").write_text(json.dumps(dict(expected=expected,control_raw_sha256=sha(raw),control_native_sha256=sha(native),source_sha256_before_and_after=source_sha,actual_prior_driver=cmd,compiler_sha256=sha(tools/"clang")),indent=2)+"\n")
 # Corrected actual old compile will continue with exactly the same cmd.
