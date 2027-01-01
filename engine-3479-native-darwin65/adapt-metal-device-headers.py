#!/usr/bin/env python3
"""Narrow public ABI declarations for the eight remaining Impeller device files.

No implementation, symbol stubs, or proprietary SDK material. API signatures
from public Apple Metal documentation and open-source objc2/icrate bindings.
The compatibility patch is emitted along with the compiler evidence.
"""
import difflib
import pathlib
import re
import sys

sdk = pathlib.Path(sys.argv[1])
patch = pathlib.Path(sys.argv[2])
metal = sdk / "System/Library/Frameworks/Metal.framework/Headers"
chunks = []

def edit(path, fn):
    old = path.read_text()
    new = fn(old)
    assert new != old, path
    path.write_text(new)
    name = str(path.relative_to(sdk))
    chunks.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "a/"+name, "b/"+name))

def add(path, value):
    assert not path.exists(), path
    path.write_text(value)
    name = str(path.relative_to(sdk))
    chunks.extend(difflib.unified_diff([], value.splitlines(True), "/dev/null", "b/"+name))

def replace_once(s, anchor, replacement):
    assert s.count(anchor) == 1, anchor
    return s.replace(anchor, replacement)

def device(s):
    s = replace_once(s, "MTLGPUFamilyMac2 = 2002,", "MTLGPUFamilyMac1 = 2001, MTLGPUFamilyMac2 = 2002, MTLGPUFamilyMacCatalyst1 = 4001,")
    anchor = "- (nullable id<MTLLibrary>)newLibraryWithURL:"
    s = replace_once(s, anchor, "- (nullable id<MTLLibrary>)newLibraryWithFile:(NSString *)filepath error:(NSError **)error;\n"+anchor)
    anchor = "- (void)newComputePipelineStateWithFunction:(id<MTLFunction>)computeFunction completionHandler:"
    return replace_once(s, anchor, "- (void)newComputePipelineStateWithDescriptor:(MTLComputePipelineDescriptor *)descriptor options:(MTLPipelineOption)options completionHandler:(MTLNewComputePipelineStateWithReflectionCompletionHandler)completionHandler;\n"+anchor)

edit(metal / "MTLDevice.h", device)
add(metal / "MTLFunctionLog.h", """#pragma once
#import <Foundation/Foundation.h>
NS_ASSUME_NONNULL_BEGIN
@protocol MTLFunctionLog <NSObject>
@property (readonly) NSString *description;
@end
@protocol MTLLogContainer <NSObject, NSFastEnumeration>
@end
NS_ASSUME_NONNULL_END
""")
def command(s):
    s = replace_once(s, "NS_ASSUME_NONNULL_BEGIN", "#import <Metal/MTLFunctionLog.h>\nNS_ASSUME_NONNULL_BEGIN")
    anchor = "@protocol MTLCommandBuffer <NSObject>"
    s = replace_once(s, anchor, """typedef NS_ENUM(NSInteger, MTLCommandEncoderErrorState) {
    MTLCommandEncoderErrorStateUnknown = 0,
    MTLCommandEncoderErrorStateCompleted = 1,
    MTLCommandEncoderErrorStateAffected = 2,
    MTLCommandEncoderErrorStatePending = 3,
    MTLCommandEncoderErrorStateFaulted = 4,
};
MTL_EXTERN NSErrorUserInfoKey const MTLCommandBufferEncoderInfoErrorKey;
@protocol MTLCommandBufferEncoderInfo <NSObject>
@property (readonly) NSString *label;
@property (readonly) NSArray<NSString *> *debugSignposts;
@property (readonly) MTLCommandEncoderErrorState errorState;
@end
"""+anchor)
    return replace_once(s, "@property (nullable, readonly) NSError *error;", "@property (nullable, readonly) NSError *error;\n@property (readonly) id<MTLLogContainer> logs;")
edit(metal / "MTLCommandBuffer.h", command)
add(metal / "MTLCaptureManager.h", """#pragma once
#import <Foundation/Foundation.h>
NS_ASSUME_NONNULL_BEGIN
@protocol MTLDevice;
@protocol MTLCaptureScope <NSObject>
@property (nullable, copy) NSString *label;
- (void)beginScope;
- (void)endScope;
@end
@interface MTLCaptureManager : NSObject
+ (MTLCaptureManager *)sharedCaptureManager;
- (id<MTLCaptureScope>)newCaptureScopeWithDevice:(id<MTLDevice>)device;
@property (nullable, retain) id<MTLCaptureScope> defaultCaptureScope;
@property (readonly, getter=isCapturing) BOOL capturing;
@end
NS_ASSUME_NONNULL_END
""")
edit(metal / "Metal.h", lambda s: replace_once(s, "#import <Metal/MTLDevice.h>", "#import <Metal/MTLDevice.h>\n#import <Metal/MTLCaptureManager.h>"))
def vector(s):
    # The public isim header uses a C-only spelling in Objective-C++. Preserve
    # the original functions and bodies; bool is its C++ spelling.
    count = len(re.findall(r"\b_Bool\b", s))
    assert count > 0
    s = re.sub(r"\b_Bool\b", "__ISIM_VECTOR_BOOL", s)
    return "#ifdef __cplusplus\n#define __ISIM_VECTOR_BOOL bool\n#else\n#define __ISIM_VECTOR_BOOL _Bool\n#endif\n"+s+"\n#undef __ISIM_VECTOR_BOOL\n"
edit(sdk / "usr/include/simd/vector.h", vector)
edit(sdk / "usr/include/simd/matrix.h", vector)
patch.write_text("".join(chunks))
print("Narrow public Metal declarations and C++ bool spelling added; no API implementations")
