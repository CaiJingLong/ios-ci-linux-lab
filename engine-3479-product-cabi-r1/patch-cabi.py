import pathlib,sys,re,hashlib,difflib,subprocess
P=pathlib.Path;sdk,out=map(P,sys.argv[1:3]);i=int(sys.argv[3]);e=out/'cabi-public-evidence';e.mkdir(exist_ok=True)
f='bsd/sys/fcntl.h' if i==0 else 'bsd/sys/time.h'
blob='0fceed9045da36a4295fd318715b8bd06212164a' if i==0 else 'cf5e3d39a20fe64623ae71fff6871e6d64709156'
dig='0f93c8918a70ffafe20bfe9c72e671fde67438cbee9f9de8c2f87b5c704c9a9e' if i==0 else '863406e0dbf0b08d6bf8558026207496e292c4c3698f0a85da6706316e6a1ba5'
url='https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/'+f
public=e/('xnu-'+P(f).name);subprocess.run(['curl','-fLsS','--max-time','120',url,'-o',str(public)],check=True)
b=public.read_bytes();assert hashlib.sha256(b).hexdigest()==dig and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blob
name=['open','utimes','gettimeofday'][i]
actual=['int     open(const char *, int, ...) __DARWIN_ALIAS_C(open);','int     utimes(const char *, const struct timeval *);','int     gettimeofday(struct timeval * __restrict, void * __restrict);'][i]
s=b.decode();assert actual in s and '__BEGIN_DECLS' in s[:s.index(actual)].split('__END_DECLS')[-1]
# Match actual compatibility declarations, not call sites or fake provider.
candidates=[sdk/'usr/include/fcntl.h',sdk/'usr/include/sys/fcntl.h'] if i==0 else [sdk/'usr/include/sys/time.h',sdk/'usr/include/time.h']
hits=[]
for p in candidates:
 if p.is_file():
  text=p.read_text()
  for m in re.finditer(r'(?m)^\s*(?:extern\s+)?int\s+'+name+r'\s*\([^;\n]*\)\s*;',text):hits.append((p,text,m))
assert len(hits)==1,[(str(p),m.group(0)) for p,t,m in hits]
p,old,m=hits[0];decl=m.group(0).strip()
# Preserve exact compatibility declared type. Check measured public ABI
# arity and type spelling, and wrap only that one C prototype.
assert (i!=0 or '...' in decl) and (i!=1 or 'timeval' in decl and 'const' in decl) and (i!=2 or 'timeval' in decl and 'void' in decl)
replacement='\n#ifdef __cplusplus\nextern "C" {\n#endif\n'+decl+'\n#ifdef __cplusplus\n}\n#endif\n'
new=old[:m.start()]+replacement+old[m.end():]
assert new[:m.start()]+m.group(0)+new[m.start()+len(replacement):]==old
p.write_text(new)
(e/'declaration-only.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=str(p.relative_to(sdk))+'.before',tofile=str(p.relative_to(sdk))+'.after')))
import json
(e/'public-declaration-receipt.json').write_text(json.dumps({'api':name,'public_url':url,'public_source_git_blob':blob,'public_source_sha256':dig,'exact_public_prototype':actual,'compat_header':str(p.relative_to(sdk)),'original_decl':decl,'before_sha256':hashlib.sha256(old.encode()).hexdigest(),'after_sha256':hashlib.sha256(new.encode()).hexdigest(),'only_linkage_changed':True,'new_provider_body':False},indent=2)+'\n')
fixture=['#include <fcntl.h>\nextern "C" int lab_cabi(const char *p) { return open(p,0); }\n','#include <sys/time.h>\nextern "C" int lab_cabi(const char *p,const timeval *t) { return utimes(p,t); }\n','#include <sys/time.h>\nextern "C" int lab_cabi(timeval *t) { return gettimeofday(t,nullptr); }\n'][i]
(e/'abi-fixture.cpp').write_text(fixture)
