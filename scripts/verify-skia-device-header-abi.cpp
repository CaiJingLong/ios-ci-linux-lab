#include <CoreFoundation/CoreFoundation.h>
#include <CoreGraphics/CoreGraphics.h>
#include <CoreText/CoreText.h>

static_assert(sizeof(CFAllocatorContext) == 72);
static_assert(offsetof(CFAllocatorContext, deallocate) == 56);
static_assert(sizeof(CFIndex) == 8);
static_assert(kCTFontOldStyleSerifsClass == (1u << 28));
static_assert(kCTFontSlabSerifsClass == (5u << 28));
static_assert(kCTFontScriptsClass == (10u << 28));
static_assert(kCTFontFormatUnrecognized == 0 && kCTFontFormatBitmap == 5);
static_assert(kCFStringTokenizerUnitWord == 0 && kCFStringTokenizerTokenNone == 0);
// Compile-only declarations; the real OS must resolve all symbols at link/runtime.
void probe(CGContextRef c, CFArrayRef a, CFCharacterSetRef chars, CFStringRef str,
           CFDictionaryRef dict, CGDataProviderRef profile, const UInt8* bytes) {
    CFArrayApplyFunction(a, CFRangeMake(0, 0), nullptr, nullptr);
    auto b = CFCharacterSetCreateBitmapRepresentation(kCFAllocatorDefault, chars);
    auto d = CFDataCreateWithBytesNoCopy(kCFAllocatorDefault, bytes, 0, kCFAllocatorNull);
    auto t = CFStringTokenizerCreate(kCFAllocatorDefault, str, CFRangeMake(0, 0), kCFStringTokenizerUnitWord, nullptr);
    auto a2 = CFAttributedStringCreate(kCFAllocatorDefault, str, dict);
    auto color = CGColorSpaceCreateICCBased(3, nullptr, profile, nullptr);
    CGContextSetAllowsFontSubpixelQuantization(c, false);
    CGContextSetShouldSubpixelQuantizeFonts(c, false);
    CGContextSetAllowsFontSubpixelPositioning(c, false);
    CGContextSetShouldSubpixelPositionFonts(c, false);
    CGContextSetShouldSmoothFonts(c, false);
    CFShow(a2);
    (void)b; (void)d; (void)t; (void)color; (void)CFStringGetSystemEncoding();
}
