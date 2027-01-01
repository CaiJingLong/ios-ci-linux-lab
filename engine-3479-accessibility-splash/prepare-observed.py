#!/usr/bin/env python3
import pathlib,sys,zipfile,json,hashlib,re,difflib,shutil
work,out,base=map(pathlib.Path,sys.argv[1:])
port=work/'port'; port.mkdir()
for n in ('FlutterAccessibilityFeatures.h','FlutterAccessibilityFeatures.m','PublicAccessibilityImports.h','verify_ax_header.m','test_compatibility.m','observed-proof.py'):
 shutil.copyfile(base/n,port/n)
prior=zipfile.ZipFile(work/'prior.zip')
for n in ('FlutterAccessibilityFeatures.h','FlutterAccessibilityFeatures.m','PublicAccessibilityImports.h'):
 assert (port/n).read_bytes()==prior.read(n),n
old=(out/'old-AccessibilityFeatures.swift').read_text(); current=(out/'current-AccessibilityFeatures.swift').read_text()
assert re.sub(r'\bpublic ', '',old)==current
assert old.count("if #available(iOS 18.0, *)")==3 and old.count("@available(iOS 18.0, *)")==2
assert "var onOffSwitchLabelsDidChangeNotification: String" in old
mapping={
 "AXAnimatedImagesEnabled":"_$sSo21AccessibilitySettingsV0A0E21animatedImagesEnabledSbvgZ",
 "AXPrefersNonBlinkingTextInsertionIndicator":"_$sSo21AccessibilitySettingsV0A0E40prefersNonBlinkingTextInsertionIndicatorSbvgZ",
 "AXAnimatedImagesEnabledDidChangeNotification":"_$sSo21AccessibilitySettingsV0A0E42animatedImagesEnabledDidChangeNotificationSo18NSNotificationNameavgZ"}
stock=zipfile.ZipFile(work/'old-stock.zip')
nm=stock.read("llvm-nm-undefined.txt").decode()
chain=stock.read("llvm-chain-fixups.txt").decode()
loads=stock.read("llvm-dylibs-used.txt").decode()
assert "/System/Library/Frameworks/Accessibility.framework/Accessibility" in loads
for name in list(mapping.values())+["_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification"]:
 assert re.search(r"\(undefined\) weak external "+re.escape(name)+r" \(from Accessibility\)",nm),name
 assert re.search(r"lib_ordinal = 32 \(Accessibility\)\s+weak_import = 1\s+name_offset = \d+ \("+re.escape(name)+r"\)",chain),name
for raw in mapping:
 assert not re.search(r"external _"+raw+r" \(",nm)
meta=json.loads(stock.read("public-import-contract.json"))
# exact variant record structure proven by live inspection; retain matching immutable metadata.
records={}
def records_walk(o):
 if isinstance(o,dict):
  for k,v in o.items():
   if isinstance(v,dict) and 'observed_imports' in v and 'load_dylibs' in v:
    records[k]=v
   else: records_walk(v)
 elif isinstance(o,list):
  for x in o: records_walk(x)
records_walk(meta)
assert len(records)==2,records.keys()
for key,v in records.items():
 for sym in list(mapping.values())+["_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification"]:
  rows=v["observed_imports"][sym]
  assert {x["source"] for x in rows}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"}
  assert all(x["ordinal"]==32 and x["weak_reference"] and x["install_name"]=="/System/Library/Frameworks/Accessibility.framework/Accessibility" for x in rows)
 assert v["load_dylibs"][31]=={"ordinal":32,"install_name":"/System/Library/Frameworks/Accessibility.framework/Accessibility","load_command":"0x80000018","current_version":65536,"compatibility_version":65536},key
current_abi=zipfile.ZipFile(work/"current-abi.zip")
h="\n".join(x["excerpt"] for x in json.loads(current_abi.read("official-swift-accessibility-disassembly-excerpts.json")))
assert "4718:" in h and "and\tw0, w0, #0x1" in h and "480c:" in h
assert "435c:" in h and "mov\tx19, x0" in h and "4364:" in h and "_unconditionallyBridgeFromObjectiveC" in h and "4374:" in h and "_objc_release" in h
docs=json.loads(zipfile.ZipFile(work/"apple-docs.zip").read("swift-availability-docs.json"))
for name in ["animatedImagesEnabled","prefersNonBlinkingTextInsertionIndicator","animatedImagesEnabledDidChangeNotification"]:
 assert any(x["name"]=="iOS" and x["introducedAt"]=="18.0" for x in docs[name]["platforms"])
assert "typedef NSString * NSNotificationName;" in docs["NSNotificationName"]["declarations"]
p=port/"PublicAccessibilityImports.h"; before=p.read_text(); after=before
for raw,sym in mapping.items():
 name="FlutterObserved"+raw
 if raw.endswith("Notification"):
  src="extern NSNotificationName const "+raw+" AX_NEW_API(17.0);"
  dst="#ifdef FLUTTER_AX_HOST_TEST\n"+src+"\n#define "+name+"() "+raw+"\n#else\nextern NSNotificationName "+name+"(void) __asm(\""+sym+"\") __attribute__((swiftcall, ns_returns_retained)) AX_NEW_API(18.0);\n#endif"
 else:
  version="17.0" if raw=="AXAnimatedImagesEnabled" else "18.0"
  src="extern BOOL "+raw+"(void) AX_NEW_API("+version+");"
  dst="#ifdef FLUTTER_AX_HOST_TEST\n"+src+"\n#define "+name+" "+raw+"\n#else\nextern BOOL "+name+"(void) __asm(\""+sym+"\") __attribute__((swiftcall)) AX_NEW_API(18.0);\n#endif"
 assert after.count(src)==1;after=after.replace(src,dst)
p.write_text(after)
(out/"declaration-only.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True))))
p=port/"FlutterAccessibilityFeatures.m"; before=p.read_text();after=before
for raw,sym in mapping.items():
 src=raw if raw.endswith("Notification") else raw+"()"
 dst="FlutterObserved"+raw+"()"
 assert after.count(src)==1
 after=after.replace(src,dst)
reverse=after
for raw,sym in mapping.items(): reverse=reverse.replace("FlutterObserved"+raw+"()",raw if raw.endswith("Notification") else raw+"()")
assert reverse==before
p.write_text(after)
(out/"source-call-only.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True))))
(out/"observed-contract.json").write_text(json.dumps({"old_source_pin":"89c39edfdfae2949f6806e4a315c0c08522238b7","old_source_blob":"46b3b70babbf7b719bcf403b66b587efba4dc216","old_stock_artifact":18379498573,"mapping":mapping,"stock_observations":[line for line in nm.splitlines() if any(s in line for s in mapping.values())],"both_old_stock_variants":list(records),"current_abi_disassembly_artifact":18334385136,"current_abi_same_source_body_except_public_modifier":True,"notification_return_ownership":"same-body original official current stock getter result x0 is bridged to Swift String then objc_release, retained NSString return; explicit real Swiftcc declaration only","public_docs":docs,"original_ios18_guard_preserved":True,"canonical_credit":0,"physical_device_verified":False,"apple_sdk_used":False},indent=2)+"\n")
