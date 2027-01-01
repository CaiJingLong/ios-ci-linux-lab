#!/usr/bin/env python3
import pathlib,sys,zipfile,hashlib,re,subprocess,tempfile,shutil
sdk,out,artifact=map(pathlib.Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(artifact.read_bytes())=='241258da8652debc1c2f1abbe7ccda36cc0bd0bbc31d48f41505d1836394d728'
with zipfile.ZipFile(artifact) as z:
 assert z.testzip() is None
 patches={n:z.read(n) for n in ('skia-public-headers.patch','objc4-nil-public-header.patch','openat-linkage-only.patch')}
 assert sha(patches['skia-public-headers.patch'])=='99fda75303c8ac52fd38f28ff25d2c4debab8ece3a025e0773c972f48522fd9b'
 assert sha(patches['objc4-nil-public-header.patch'])=='92073cda47e6f8783da9b990911b66144b0f3e06744028d05da56d345a808a66'
for n,b in patches.items():(out/('old-skia-'+n)).write_bytes(b)
fws=sdk/'System/Library/Frameworks';data=patches['skia-public-headers.patch'].decode()
files=set(re.findall(r'(?m)^\+\+\+ b/([A-Za-z0-9]+/[A-Za-z0-9_.-]+)$',data));assert len(files)==11,files
with tempfile.TemporaryDirectory() as td:
 root=pathlib.Path(td)
 def dst(name):
  framework,file=name.split('/');return fws/(framework+'.framework')/'Headers'/file
 for n in sorted(files):
  p=root/n;p.parent.mkdir(parents=True,exist_ok=True);original=dst(n)
  if original.exists():shutil.copyfile(original,p)
 subprocess.run(['patch','--batch','--forward','-p1','-d',str(root),'-i',str((out/'old-skia-skia-public-headers.patch').resolve())],check=True)
 for n in sorted(files):
  p=root/n;assert p.is_file();shutil.copyfile(p,dst(n))
for name,target in [('objc4-nil-public-header.patch',fws/'CoreFoundation.framework/Headers/CoreFoundation.h'),('openat-linkage-only.patch',sdk/'usr/include/fcntl.h')]:
 subprocess.run(['patch','--batch','--forward',str(target),str(out/('old-skia-'+name))],check=True)
print('EXACT_PRIOR_SKIA_PUBLIC_PATCHES_APPLIED',len(files),flush=True)
