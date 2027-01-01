#!/usr/bin/env python3
"""Replay exact public declaration repairs observed in real prior source builds."""
import pathlib,sys,hashlib,json,zipfile,difflib
sdk,out,prior=map(pathlib.Path,sys.argv[1:])
b=prior.read_bytes(); assert len(b)==3043128 and hashlib.sha256(b).hexdigest()=="911ab2a48fc2a51f5612cb5573fb1b5334c0049c40fabd11a0234547f1b1615e"
with zipfile.ZipFile(prior) as z:
 assert z.testzip() is None
 proof=json.loads(z.read("public-corevideo-create-declaration.json"))
 assert proof["precise_identifier"]=="c:@F@CVMetalTextureCacheCreate" and proof["doc_sha256"]=="6601bc29c56de10ebfe91af7f4dd4ca024d9988ce152f2d366e12499b9c5d49a" and proof["no_implementation"] is True
 assert proof["actual_objc_declaration"]=="extern CVReturn CVMetalTextureCacheCreate(CFAllocatorRef allocator, CFDictionaryRef cacheAttributes, id<MTLDevice>metalDevice, CFDictionaryRef textureAttributes, CVMetalTextureCacheRef*cacheOut);"
import pathlib,sys,difflib
p=sdk/"System/Library/Frameworks/CoreFoundation.framework/Headers/CoreFoundation.h";apple=(out/"apple-APSL-objc4-818.2-objc.h").read_text()
assert '#ifndef nil\n# if __has_feature(cxx_nullptr)\n#   define nil nullptr\n# else\n#   define nil __DARWIN_NULL\n# endif\n#endif' in apple
s=p.read_text();new=s+'\n// Public objc4-818.2 C++ nullptr spelling; CoreFoundation compatibility only.\n#if defined(__cplusplus) && __has_feature(cxx_nullptr)\n#ifndef nil\n#define nil nullptr\n#endif\n#endif\n'
p.write_text(new);(out/'public-objc-nil-compatibility.patch').write_text(''.join(difflib.unified_diff(s.splitlines(True),new.splitlines(True),'CoreFoundation.before.h','CoreFoundation.after.h')))
import pathlib,sys,re,difflib,subprocess
cv=sdk/'System/Library/Frameworks/CoreVideo.framework/Headers'; cm=sdk/'System/Library/Frameworks/CoreMedia.framework/Headers/CoreMedia.h'
expected={'CVPixelBuffer.h':'a54877f1bfa387fb0deb7db9af4e73b2fa1b6fa7','CVImageBuffer.h':'880c9840fbf652c286813c0113e8f577c9c4c58c','CVBuffer.h':'66018670886758140758b53a8fc84315331b7199'}
for name,sha in expected.items():
    p=cv/name; assert p.is_file()
    assert subprocess.check_output(['git','hash-object',str(p)],text=True).strip()==sha,(name,sha)
    (out/(name+'.public-isim')).write_bytes(p.read_bytes())
assert 'typedef CVImageBufferRef CVPixelBufferRef;' in (cv/'CVPixelBuffer.h').read_text()
assert 'typedef CVBufferRef CVImageBufferRef;' in (cv/'CVImageBuffer.h').read_text()
assert 'typedef struct CV_BRIDGED_TYPE(id) __CVBuffer *CVBufferRef;' in (cv/'CVBuffer.h').read_text()
# No duplicate, guessed or competing definition of Apple's opaque cache type.
cache=cv/'CVMetalTextureCache.h'; assert not cache.exists(),cache
assert not any(re.search(r'typedef[^;]+\bCVMetalTextureCacheRef\s*;',p.read_text(errors='replace')) for p in cv.glob('*.h'))
cache_text='''#pragma once
// Apple CoreVideo public declared function signatures and nominal opaque reference;
// no implementations or private object layout.
// https://developer.apple.com/documentation/corevideo/cvmetaltexturecache?language=objc
#include <CoreVideo/CVImageBuffer.h>
typedef struct __CVMetalTextureCache * CVMetalTextureCacheRef;
#ifdef __OBJC__
#import <Metal/Metal.h>
typedef CVImageBufferRef CVMetalTextureRef;
__BEGIN_DECLS
CV_EXPORT void CVMetalTextureCacheFlush(CVMetalTextureCacheRef textureCache, CVOptionFlags options);
CV_EXPORT CVReturn CVMetalTextureCacheCreateTextureFromImage(CFAllocatorRef allocator,
    CVMetalTextureCacheRef textureCache, CVImageBufferRef sourceImage,
    CFDictionaryRef textureAttributes, MTLPixelFormat pixelFormat, size_t width,
    size_t height, size_t planeIndex, CVMetalTextureRef* textureOut);
CV_EXPORT id<MTLTexture> CVMetalTextureGetTexture(CVMetalTextureRef image);
__END_DECLS
#endif
'''
cache.write_text(cache_text)
s=cm.read_text();new=s+'\n// Explicit CoreVideo imports for original public FlutterTexture protocol.\n#include <CoreVideo/CVPixelBuffer.h>\n#include <CoreVideo/CVMetalTextureCache.h>\n'
cm.write_text(new)
patch=''.join(difflib.unified_diff(s.splitlines(True),new.splitlines(True),'CoreMedia.before.h','CoreMedia.after.h'))+''.join(difflib.unified_diff([],cache_text.splitlines(True),'/dev/null','CVMetalTextureCache.h'))
(out/'public-corevideo-opaque-import.patch').write_text(patch)
(out/'public-corevideo-evidence.txt').write_text('Existing source-pinned isim v0.36.0 CVBuffer.h, CVImageBuffer.h, CVPixelBuffer.h. Apple developer public exact nominal typedef docs:\nhttps://developer.apple.com/documentation/CoreVideo/CVPixelBuffer?changes=l_2&language=objc\nhttps://developer.apple.com/documentation/corevideo/cvimagebuffer?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecache?changes=lat_7_5_6&language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexture?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecacheflush%28_%3A_%3A%29?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecachecreatetexturefromimage%28_%3A_%3A_%3A_%3A_%3A_%3A_%3A_%3A_%3A%29?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturegettexture%28_%3A%29?language=objc\nExisting original Flutter source and imports are unchanged. Only public declarations, no implementation or private layout.\n')
print('COREVIDEO_PUBLIC_ALIASES_RESTORED',flush=True)
declaration=proof["actual_objc_declaration"]
cache=sdk/"System/Library/Frameworks/CoreVideo.framework/Headers/CVMetalTextureCache.h";before=cache.read_text()
assert "CVMetalTextureCacheCreate(" not in before and before.count("CV_EXPORT void CVMetalTextureCacheFlush")==1
after=before.replace("CV_EXPORT void CVMetalTextureCacheFlush",declaration+"\nCV_EXPORT void CVMetalTextureCacheFlush")
cache.write_text(after)
(out/"public-corevideo-create-declaration.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="prior-public-compatibility",tofile="documented-cache-create")))
(out/"public-replay-proof.json").write_text(json.dumps({"prior_successful_producer_artifact":18323794482,"exact_zip_sha":"911ab2a48fc2a51f5612cb5573fb1b5334c0049c40fabd11a0234547f1b1615e","original_public_apple_objc4_nil_blob":"9e22d909ab5a0c8bda41ed3062b36c947d02d659","corevideo_create_declaration":proof,"no_implementations":True},indent=2)+"\n")
