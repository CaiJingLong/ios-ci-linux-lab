#!/usr/bin/env python3
"""Generate deterministic differential test fixtures and candidate from exact retained source."""
import argparse, hashlib, json, pathlib, subprocess, zipfile
ap=argparse.ArgumentParser()
ap.add_argument("archive",type=pathlib.Path)
ap.add_argument("work",type=pathlib.Path)
a=ap.parse_args()
a.work.mkdir(parents=True,exist_ok=True)
raw=a.archive.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="2e057dac7a18128128d77167363d810cad48f166712aa143a123116b921ccf7a"
with zipfile.ZipFile(a.archive) as z:
    for n in ["ConnectionCollection.swift","FlutterConnectionCollection.h","FlutterConnectionCollection.m","FlutterConnectionCollection.o","LICENSE"]:
        b=z.read(n)
        (a.work/n).write_bytes(b)
assert hashlib.sha256((a.work/"FlutterConnectionCollection.o").read_bytes()).hexdigest()=="2f485f4e1f65ac7252c0e7842ea3c99f21429dd2001762e799183d5b3116ebdf"
assert subprocess.check_output(["git","hash-object",str(a.work/"ConnectionCollection.swift")],text=True).strip()=="686bd7d8c278f765ba48854fc7b0e604c38ab3cf"
old=(a.work/"FlutterConnectionCollection.m").read_text()
def edit(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
candidate=old
candidate=edit(candidate,"  NSMutableDictionary<NSString*, NSNumber*>* _connections;","  NSMutableDictionary<NSString*, NSNumber*>* _connections;\n  NSMutableDictionary<NSString*, NSString*>* _originalSpellings;")
candidate=edit(candidate,"    _connections = [NSMutableDictionary dictionary];","    _connections = [NSMutableDictionary dictionary];\n    _originalSpellings = [NSMutableDictionary dictionary];")
candidate=edit(candidate,"  _connections[channel] = @(_counter);","  // Swift String keys are canonically equivalent (Unicode NFC), but NSString\n  // dictionary keys use literal equality. Preserve the first spelling in each\n  // active key slot, as Swift _NativeDictionary.setValue updates only its value.\n  NSString* normalized = channel.precomposedStringWithCanonicalMapping;\n  if (!_connections[normalized]) {\n    _originalSpellings[normalized] = [channel copy];\n  }\n  _connections[normalized] = @(_counter);")
candidate=edit(candidate,"      [_connections removeObjectForKey:channel];\n      return channel;","      NSString* original = _originalSpellings[channel];\n      [_connections removeObjectForKey:channel];\n      [_originalSpellings removeObjectForKey:channel];\n      return original;")
(a.work/"FlutterConnectionCollection.candidate.m").write_text(candidate)
# Generate input from UTF-8 bytes rather than compiler/source normalization.
scenarios=[
 ("ascii", [("a","alpha"),("a","beta"),("a","alpha"),("c",1),("c",2),("c",3),("c",3),("c",0),("c",-1),("e",-5),("e",0),("e",7)]),
 ("nfc-first", [("a","caf\u00e9"),("a","cafe\u0301"),("c",1),("c",2),("a","cafe\u0301"),("c",3)]),
 ("nfd-first", [("a","cafe\u0301"),("a","caf\u00e9"),("c",1),("c",2),("a","caf\u00e9"),("c",3)]),
 ("hangul", [("a","\uac00"),("a","\u1100\u1161"),("c",1),("c",2)]),
 ("combining-order", [("a","a\u0323\u0301"),("a","a\u0301\u0323"),("c",1),("c",2)]),
 ("no-compatibility-fold", [("a","\ufb01"),("a","fi"),("c",1),("c",2)]),
 ("case", [("a","A"),("a","a"),("c",1),("c",2)]),
 ("distinct-emoji", [("a","\U0001f469\u200d\U0001f4bb"),("a","\U0001f469\U0001f4bb"),("c",1),("c",2)]),
 ("empty", [("a",""),("a",""),("c",1),("c",2),("a",""),("c",3)]),
 ("embedded-nul", [("a","x\x00caf\u00e9"),("a","x\x00cafe\u0301"),("a","x"),("c",1),("c",2),("c",3)]),
]
(a.work/"operations.json").write_text(json.dumps(scenarios,ensure_ascii=True,indent=2)+"\n")
swift=(a.work/"ConnectionCollection.swift").read_text()
# ObjC interoperability is unavailable on the Linux Swift host. Remove only the
# Objective-C annotations, keeping original Swift behavior/source and bodies.
assert swift.count("@objc(FlutterConnectionCollection)")==1
swift=swift.replace("@objc(FlutterConnectionCollection)","")
assert swift.count("@objc ")==3
swift=swift.replace("@objc ","")
assert "@objc" not in swift
swift += '\nfunc trace(_ name:String,_ index:Int,_ kind:String,_ value:String) { print("CC_TRACE|\\(name)|\\(index)|\\(kind)|\\(value)") }\n'
swift += 'func text(_ v:String) -> String { v.utf8.map { String(format:"%02x", Int($0)) }.joined() }\n'
objc = '''#import "FlutterConnectionCollection.h"
#include <stdio.h>
#include <inttypes.h>
static NSString *text(const unsigned char *p, NSUInteger n) {
  return [[NSString alloc] initWithBytes:p length:n encoding:NSUTF8StringEncoding];
}
static void digits(NSString* s) {
  NSData* d = [s dataUsingEncoding:NSUTF8StringEncoding];
  const unsigned char *p = d.bytes;
  for (NSUInteger i=0;i<d.length;i++) printf("%02x", (unsigned)p[i]);
}
int main(void) {
  @autoreleasepool {
'''
for name,ops in scenarios:
    swift += "do { let c = ConnectionCollection()\n"
    objc += "{ FlutterConnectionCollection *c = [[FlutterConnectionCollection alloc] init];\n"
    for i,(kind,arg) in enumerate(ops):
        if kind=="a":
            b=arg.encode("utf8"); bs=", ".join(str(x) for x in b) or "0"
            swift += f'trace("{name}",{i},"a",String(c.acquireConnection(forChannel: String(bytes:[{", ".join(str(x) for x in b)}],encoding:.utf8)!)))\n'
            objc += f'printf("CC_TRACE|{name}|{i}|a|%" PRId64 "\\n", [c acquireConnectionForChannel:text((const unsigned char[]){{{bs}}}, {len(b)})]);\n'
        elif kind=="c":
            swift += f'trace("{name}",{i},"c",text(c.cleanupConnection(withID:{arg})))\n'
            objc += f'printf("CC_TRACE|{name}|{i}|c|"); digits([c cleanupConnectionWithID:{arg}]); printf("\\n");\n'
        else:
            swift += f'trace("{name}",{i},"e",String(ConnectionCollection.makeErrorConnection(errorCode:{arg})))\n'
            objc += f'printf("CC_TRACE|{name}|{i}|e|%" PRId64 "\\n", [FlutterConnectionCollection makeErrorConnectionWithErrorCode:{arg}]);\n'
    swift += "}\n"
    objc += "}\n"
objc += "  }\n  return 0;\n}\n"
(a.work/"main.swift").write_text(swift)
(a.work/"test.m").write_text(objc)
print("PREPARED",len(scenarios),sum(len(ops) for _,ops in scenarios),"operations")
