import pathlib,sys,hashlib,re,zipfile,json,subprocess
sdk,out,iosurface,notification=map(pathlib.Path,sys.argv[1:])
fw=sdk/'System/Library/Frameworks'
cf=out/'public-cf-source'
p=fw/'CoreFoundation.framework/Headers/CoreFoundation.h'
def line(file,pat):
 m=re.findall(pat,(cf/file).read_text(),re.M);assert len(m)==1,(file,pat,m)
 return m[0].strip()
rows=[line('CFBase.h',r'^\s*(typedef int64_t\s+SInt64;)'),line('CFBase.h',r'^\s*(typedef double\s+Float64;)'),
      line('CFBase.h',r'^(typedef const struct CF_BRIDGED_TYPE\(NSNull\) __CFNull \* CFNullRef;)').replace('CF_BRIDGED_TYPE(NSNull) ',''),
      'extern '+line('CFBase.h',r'^(const CFNullRef kCFNull;)'),
      line('CFData.h',r'^(CFDataRef CFDataCreateWithBytesNoCopy\([^\n]+;).*'),
      line('CFString.h',r'^(CFStringRef CFStringCreateWithCStringNoCopy\([^\n]+;).*'),
      line('CFString.h',r'^(CFStringRef CFStringCreateFromExternalRepresentation\([^\n]+;).*'),
      line('CFString.h',r'^(CFIndex CFStringGetBytes\([^\n]+;).*')]
existing='\n'.join(x.read_text(errors='replace') for x in p.parent.glob('*.h'))
if not re.search(r'typedef[^;]+\bCFPropertyListRef\s*;',existing):
 rows.append(line('CFBase.h',r'^(typedef CFTypeRef CFPropertyListRef;)'))
if not re.search(r'typedef[^;]+\bCFErrorRef\s*;',existing):
 rows.append(line('CFError.h',r'^(typedef struct CF_BRIDGED_TYPE\(NSError\) __CFError \* CFErrorRef;)').replace('CF_BRIDGED_TYPE(NSError) ',''))
if not re.search(r'(?:enum|typedef)[^;{}]*\bCFPropertyListFormat\b',existing):
 m=re.search(r'typedef CF_ENUM\(CFIndex, CFPropertyListFormat\) \{([^}]+)\};',(cf/'CFPropertyList.h').read_text());assert m
 rows.append('enum CFPropertyListFormat : CFIndex {'+m.group(1)+'};')
assert re.search(r'typedef[^;]+\bCFOptionFlags\s*;',existing)
rows.append(line('CFPropertyList.h',r'^(CFPropertyListRef CFPropertyListCreateWithData\([^\n]+\)) CF_AVAILABLE\(10_6, 4_0\);')+' __attribute__((availability(ios,introduced=4.0)));')
add='\n#if defined(__cplusplus) && !defined(__OBJC__) && !defined(LAB_PUBLIC_CF_CPP_RETRY)\n#define LAB_PUBLIC_CF_CPP_RETRY\nextern "C" {\n'+'\n'.join(rows)+'\n}\n#endif\n'
p.write_text(p.read_text()+add);(out/'public-cf-retry-supplement.h').write_text(add)
# Genuine public selectors; exact previously verified declaration profile.
f=fw/'Foundation.framework/Headers/Foundation.h'
src=(out/'availability-public-source.h').read_text()
assert '#define __IOS_EXTENSION_UNAVAILABLE(_msg)  __OS_AVAILABILITY_MSG(ios_app_extension,unavailable,_msg)' in src
assert '#define __OS_AVAILABILITY_MSG(_target, _availability, _msg)  __attribute__((availability(_target,_availability,message=_msg)))' in src
gnu=(out/'public-foundation-declarations/NSBundle.h').read_text()
m=re.findall(r'^(- \(NSURL \*\) executableURL;)$',gnu,re.M);assert len(m)==1
add='\n#ifndef NS_EXTENSION_UNAVAILABLE_IOS\n#define NS_EXTENSION_UNAVAILABLE_IOS(_msg) __attribute__((availability(ios_app_extension,unavailable,message=_msg)))\n#endif\n#if defined(__OBJC__)\n@interface NSBundle (LibPublicExecutableURL)\n'+m[0]+'\n@end\n@interface NSURL (FlutterLabPublicReachability)\n- (BOOL)checkResourceIsReachableAndReturnError:(NSError**)error;\n@end\n#endif\n'
f.write_text(f.read_text()+add);(out/'public-foundation-retry-supplement.h').write_text(add)
uikit=fw/'UIKit.framework/Headers/UIKit.h'
a=(out/'public-availability-generated/AvailabilityVersions.h').read_text()
mac=re.findall(r'^#define\s+__IPHONE_13_4\s+130400\b.*$',a,re.M);assert len(mac)==1
metal=fw/'QuartzCore.framework/Headers/CAMetalLayer.h'
assert subprocess.check_output(['git','hash-object',str(metal)],text=True).strip()=='fa0b35686c9b51dd4f0dc7f3a01c6727b3913d82'
add='\n#ifndef __IPHONE_13_4\n'+mac[0]+'\n#endif\n#import <QuartzCore/CAMetalLayer.h>\n#import <CoreVideo/CoreVideo.h>\n@class UIUserNotificationSettings, UILocalNotification;\n'
add+='\n#ifndef UI_USER_INTERFACE_IDIOM\n#if defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__) && __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__ >= 150000\n#define UI_USER_INTERFACE_IDIOM() ([UIDevice currentDevice].userInterfaceIdiom)\n#endif\n#endif\n'
uikit.write_text(uikit.read_text()+add);(out/'public-uikit-retry-supplement.h').write_text(add)
ns=fw/'Foundation.framework/Headers/NSProcessInfo.h';s=ns.read_text();old="@property (readonly) BOOL isiOSAppOnMac;";new="@property (readonly, getter=isiOSAppOnMac) BOOL iOSAppOnMac;"
assert s.count(old)==1;ns.write_text(s.replace(old,new))
# Public UserNotifications delegate signatures retained from prior real compile.
assert subprocess.check_output(['git','hash-object',str(notification)],text=True).strip()=='7be6d576923114c89d0a75dd030328f7d450cfb3'
target=fw/'UserNotifications.framework/Headers/UNUserNotificationCenter.h';target.parent.mkdir(parents=True,exist_ok=True);assert not target.exists();target.write_bytes(notification.read_bytes())
(out/'UNUserNotificationCenter.public-declarations.h').write_bytes(notification.read_bytes())
# Exact prior documented status-bar/camera selector compatibility; declarations only.
for rel,add in [('UIApplication.h','\n@interface UIApplication (FlutterLabPublicStatusBar)\n- (void)setStatusBarHidden:(BOOL)hidden animated:(BOOL)animated;\n- (void)setStatusBarStyle:(UIStatusBarStyle)style animated:(BOOL)animated;\n@end\n'),('UIResponder.h','\n@interface UIResponder (FlutterLabPublicCameraText)\n- (void)captureTextFromCamera:(id)sender;\n@end\n')]:
 h=uikit.parent/rel;h.write_text(h.read_text()+add)
# Preserve previous iOSurface DocC type and selector evidence, not Apple SDK.
assert hashlib.sha256(iosurface.read_bytes()).hexdigest()=="91c4c80adac0ab90fd67b19779a115425a87868909e978dd8480af7535868565"
with zipfile.ZipFile(iosurface) as prior:
 records=json.loads(prior.read("iosurface-public-docc-proof.json"))
 assert records["class"]["external_id"]=="c:objc(cs)IOSurface"
 assert records["inUse"]["selected"]=="@property (readonly, getter=isInUse) BOOL inUse;"
 for n,eid in [("IOSurfaceAlignProperty","c:@F@IOSurfaceAlignProperty"),("IOSurfaceCreate","c:@F@IOSurfaceCreate"),("IOSurfaceSetValue","c:@F@IOSurfaceSetValue"),("MetalDeviceTexture","c:objc(pl)MTLDevice(im)newTextureWithDescriptor:iosurface:plane:")]:
  assert records[n]["external_id"]==eid and re.fullmatch("[0-9a-f]{64}",records[n]["doc_sha256"])
 nom=records["public_opaque_typedef"];assert nom["source_git_blob"]=="501c363886126d9c209e254c5f378c6a80aee4c9" and nom["declaration"]=="typedef struct __IOSurface* IOSurfaceRef;" and nom["opaque_no_layout"] is True
 sf=fw/"IOSurface.framework/Headers";sf.mkdir(parents=True,exist_ok=True)
 hdr=sf/"FlutterLabPublicIOSurfaceRef.h";assert not hdr.exists();hdr.write_bytes(prior.read("FlutterLabPublicIOSurfaceRef.h"))
 obj=sf/"IOSurfaceObjC.h";assert not obj.exists()
 decl=prior.read("IOSurfaceObjC.public-declarations.h").decode();assert "IOSurfaceRef IOSurfaceCreate(CFDictionaryRef properties);" in decl
 obj.write_text(decl);(out/"IOSurfaceObjC.public-declarations.h").write_text(decl);(out/"FlutterLabPublicIOSurfaceRef.h").write_bytes(hdr.read_bytes())
 mdecl=records["MetalDeviceTexture"]["selected"]
 metalheaders=fw/"Metal.framework/Headers"
 candidates=[(h,h.read_text(errors="replace")) for h in metalheaders.glob("*.h") if re.search(r"(?m)^@protocol\s+MTLDevice\b[^;\n]*(?:\n|$)",h.read_text(errors="replace"))]
 assert len(candidates)==1
 h,body=candidates[0]
 if "newTextureWithDescriptor:" in body and "iosurface:" in body:assert "IOSurfaceRef" in body
 else:
  match=re.search(r"(?m)^@protocol\s+MTLDevice\b[^;\n]*(?:\n|$)",body);end=body.find("@end",match.end());assert end!=-1
  h.write_text("#import <IOSurface/FlutterLabPublicIOSurfaceRef.h>\n"+body[:end]+mdecl+"\n"+body[end:])
 vals=records["public_fourcc_values"]["values"]
 assert vals["kCVPixelFormatType_64RGBAHalf"]["uint32"]==1380411457 and vals["kCVPixelFormatType_40ARGBLEWideGamut"]["uint32"]==1999908961
 cv=fw/"CoreVideo.framework/Headers/CVPixelBuffer.h";before=cv.read_text()
 add="\n#ifndef FLUTTER_LAB_PUBLIC_CV_FORMATS\n#define FLUTTER_LAB_PUBLIC_CV_FORMATS\nenum {\n"+"".join(" "+n+" = 0x%08x,\n"%v["uint32"] for n,v in vals.items() if n not in before)+"};\n#endif\n"
 if any(n not in before for n in vals):cv.write_text(before+add)
 (out/"iosurface-public-docc-proof.json").write_text(json.dumps(records,indent=2)+"\n")
print("RETRY_PRIOR_PUBLIC_DECLARATIONS_REPLAYED_NO_IMPLEMENTATIONS",flush=True)
