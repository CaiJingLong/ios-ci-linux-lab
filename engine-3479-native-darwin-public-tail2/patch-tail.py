import pathlib,sys,re,subprocess,difflib
sdk,checkout,out=map(pathlib.Path,sys.argv[1:])
p=checkout/'engine/src/flutter/shell/platform/darwin/ios/rendering_api_selection.mm'
s=p.read_text();line='#include <QuartzCore/CAEAGLLayer.h>\n'
assert subprocess.check_output(['git','hash-object',str(p)],text=True).strip()=='5c77f93c117dcc85f48ac65875e8f703a1c11a63'
assert s.count(line)==1 and s.count('CAEAGLLayer')==1
after=s.replace(line,'')
assert after.replace('#import <QuartzCore/CAMetalLayer.h>',line+'#import <QuartzCore/CAMetalLayer.h>',1)==s
p.write_text(after)
(out/'unused-legacy-import-only.patch').write_text(''.join(difflib.unified_diff(s.splitlines(True),after.splitlines(True),fromfile='original/rendering_api_selection.mm',tofile='port/rendering_api_selection.mm')))
f=sdk/'System/Library/Frameworks/Foundation.framework/Headers/Foundation.h'
src=(out/'public-NSSet.h').read_text()
m=re.findall(r'^(- \(instancetype\) initWithCapacity: \(NSUInteger\)numItems;)$',src,re.M);assert len(m)==1
decl='\n#if defined(__OBJC__)\n@interface NSMutableSet (FlutterLabPublicCapacity)\n'+m[0]+'\n@end\n#endif\n'
f.write_text(f.read_text()+decl);(out/'NSMutableSet-public-capacity-declaration.h').write_text(decl)
(out/'public-tail-evidence.txt').write_text('Only explicit unused header import removed; original renderer code untouched. Exact source-pinned GNUstep NSSet selector signature; Apple public documentation https://developer.apple.com/documentation/foundation/nsmutableset/init(capacity:)?language=objc . No implementation, no private layout.\n')
