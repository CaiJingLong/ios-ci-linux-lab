#!/usr/bin/env python3
"""Measured Skia CoreFoundation/CoreGraphics/CoreText public declarations only."""
import difflib
import pathlib
import sys

sdk, output = map(pathlib.Path, sys.argv[1:3])
frameworks = sdk / "System/Library/Frameworks"
diff = []

def path(fw, header):
    return frameworks / (fw + ".framework") / "Headers" / header

def change(fw, header, fn):
    p = path(fw, header)
    old = p.read_text() if p.exists() else ""
    new = fn(old)
    p.write_text(new)
    label = fw + "/" + header
    diff.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                     fromfile="a/" + label, tofile="b/" + label))

def insert(fw, header, marker, declarations):
    def apply(old):
        assert old.count(marker) == 1, (fw, header, marker)
        return old.replace(marker, declarations + "\n" + marker, 1)
    change(fw, header, apply)

def new(fw, header, text):
    def apply(old):
        assert not old, (fw, header)
        return text
    change(fw, header, apply)

# Apple's open-source CoreFoundation dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3:
# CFArray.h, CFBase.h, CFData.h, CFString.h, CFCharacterSet.h.
insert("CoreFoundation", "CFArray.h", "CF_IMPLICIT_BRIDGING_DISABLED", """typedef void (*CFArrayApplierFunction)(const void *, void *);
CF_EXPORT void CFArrayApplyFunction(CFArrayRef, CFRange, CFArrayApplierFunction, void *);""")
insert("CoreFoundation", "CFBase.h", "CF_IMPLICIT_BRIDGING_DISABLED\n__END_DECLS", """typedef const void *(*CFAllocatorRetainCallBack)(const void *);
typedef void (*CFAllocatorReleaseCallBack)(const void *);
typedef CFStringRef (*CFAllocatorCopyDescriptionCallBack)(const void *);
typedef void *(*CFAllocatorAllocateCallBack)(CFIndex, CFOptionFlags, void *);
typedef void *(*CFAllocatorReallocateCallBack)(void *, CFIndex, CFOptionFlags, void *);
typedef void (*CFAllocatorDeallocateCallBack)(void *, void *);
typedef CFIndex (*CFAllocatorPreferredSizeCallBack)(CFIndex, CFOptionFlags, void *);
typedef struct {
    CFIndex version;
    void *info;
    CFAllocatorRetainCallBack retain;
    CFAllocatorReleaseCallBack release;
    CFAllocatorCopyDescriptionCallBack copyDescription;
    CFAllocatorAllocateCallBack allocate;
    CFAllocatorReallocateCallBack reallocate;
    CFAllocatorDeallocateCallBack deallocate;
    CFAllocatorPreferredSizeCallBack preferredSize;
} CFAllocatorContext;
CF_EXPORT CFAllocatorRef CFAllocatorCreate(CFAllocatorRef, CFAllocatorContext *) CF_RETURNS_RETAINED;""")
insert("CoreFoundation", "CFData.h", "CF_IMPLICIT_BRIDGING_DISABLED", """CF_EXPORT CFDataRef CFDataCreateWithBytesNoCopy(CFAllocatorRef, const UInt8 *, CFIndex, CFAllocatorRef) CF_RETURNS_RETAINED;""")
insert("CoreFoundation", "CFString.h", "CF_IMPLICIT_BRIDGING_DISABLED", """CF_EXPORT CFStringEncoding CFStringGetSystemEncoding(void);
CF_EXPORT void CFShow(CFTypeRef);""")
new("CoreFoundation", "CFCharacterSet.h", """#pragma once
#include <CoreFoundation/CFData.h>
__BEGIN_DECLS
CF_EXPORT CFDataRef CFCharacterSetCreateBitmapRepresentation(CFAllocatorRef, CFCharacterSetRef) CF_RETURNS_RETAINED;
__END_DECLS
""")

# Apple public CFAttributedString and CFStringTokenizer API documentation;
# numeric tokenizer flags confirmed by the published core-foundation-sys
# binding: https://docs.rs/core-foundation-sys/latest/src/core_foundation_sys/string_tokenizer.rs.html
new("CoreFoundation", "CFAttributedString.h", """#pragma once
#include <CoreFoundation/CFBase.h>
__BEGIN_DECLS
CF_EXPORT CFAttributedStringRef CFAttributedStringCreate(CFAllocatorRef, CFStringRef, CFDictionaryRef) CF_RETURNS_RETAINED;
__END_DECLS
""")
new("CoreFoundation", "CFStringTokenizer.h", """#pragma once
#include <CoreFoundation/CFString.h>
#include <CoreFoundation/CFLocale.h>
__BEGIN_DECLS
typedef struct __CFStringTokenizer *CFStringTokenizerRef;
typedef CFOptionFlags CFStringTokenizerTokenType;
enum { kCFStringTokenizerUnitWord = 0, kCFStringTokenizerTokenNone = 0 };
CF_EXPORT CFStringTokenizerRef CFStringTokenizerCreate(CFAllocatorRef, CFStringRef, CFRange, CFOptionFlags, CFLocaleRef) CF_RETURNS_RETAINED;
CF_EXPORT CFStringTokenizerTokenType CFStringTokenizerAdvanceToNextToken(CFStringTokenizerRef);
CF_EXPORT CFStringTokenizerTokenType CFStringTokenizerGoToTokenAtIndex(CFStringTokenizerRef, CFIndex);
CF_EXPORT CFRange CFStringTokenizerGetCurrentTokenRange(CFStringTokenizerRef);
__END_DECLS
""")
change("CoreFoundation", "CoreFoundation.h", lambda old: old + """\n#include <CoreFoundation/CFCharacterSet.h>
#include <CoreFoundation/CFAttributedString.h>
#include <CoreFoundation/CFStringTokenizer.h>
""")

# Public Core Graphics CGContext and CGColorSpace APIs on Apple Developer
# Documentation (setAllowsFontSubpixelQuantization, setShouldSubpixelQuantizeFonts,
# setAllowsFontSubpixelPositioning, setShouldSubpixelPositionFonts,
# setShouldSmoothFonts, CGColorSpaceCreateICCBased).
insert("CoreGraphics", "CGContext.h", "#pragma clang arc_cf_code_audited end", """CG_EXTERN void CGContextSetAllowsFontSubpixelQuantization(CGContextRef _Nullable, bool);
CG_EXTERN void CGContextSetShouldSubpixelQuantizeFonts(CGContextRef _Nullable, bool);
CG_EXTERN void CGContextSetAllowsFontSubpixelPositioning(CGContextRef _Nullable, bool);
CG_EXTERN void CGContextSetShouldSubpixelPositionFonts(CGContextRef _Nullable, bool);
CG_EXTERN void CGContextSetShouldSmoothFonts(CGContextRef _Nullable, bool);""")
change("CoreGraphics", "CGColorSpace.h", lambda old: old.replace("#include <CoreGraphics/CGBase.h>", "#include <CoreGraphics/CGBase.h>\n#include <CoreGraphics/CGDataProvider.h>", 1))
insert("CoreGraphics", "CGColorSpace.h", "#pragma clang assume_nonnull end", """CG_EXTERN CGColorSpaceRef _Nullable CGColorSpaceCreateICCBased(size_t, const CGFloat * _Nullable, CGDataProviderRef, CGColorSpaceRef _Nullable);""")

# Apple public CoreText CTFontFormat, CTFontStylisticClass and descriptor keys.
# CTFontFormat values also confirmed in the published objc2-core-text 0.3.2 binding:
# https://docs.rs/objc2-core-text/latest/src/objc2_core_text/generated/CTFontDescriptor.rs.html
insert("CoreText", "CTFontDescriptor.h", "#pragma clang assume_nonnull end", """#define kCTFontOldStyleSerifsClass kCTFontClassOldStyleSerifs
#define kCTFontSlabSerifsClass kCTFontClassSlabSerifs
#define kCTFontScriptsClass kCTFontClassScripts
typedef CF_ENUM(uint32_t, CTFontFormat) {
    kCTFontFormatUnrecognized = 0,
    kCTFontFormatOpenTypePostScript = 1,
    kCTFontFormatOpenTypeTrueType = 2,
    kCTFontFormatTrueType = 3,
    kCTFontFormatPostScript = 4,
    kCTFontFormatBitmap = 5
};
CT_EXPORT const CFStringRef kCTFontFormatAttribute;
CT_EXPORT const CFStringRef kCTFontVariationAxesAttribute;
CT_EXPORT const CFStringRef kCTFontVariationAttribute;""")

output.write_text("".join(diff))
