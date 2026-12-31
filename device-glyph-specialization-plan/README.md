# Glyph atlas function-constant device acceptance plan
**Status: design and exact ABI audit only. No build, package, signing, or iPhone execution has occurred.** Preserve the existing v2 Clip/Solid verifier artifact 18326795162 and its current one-install test request. Integrate this fixture into the next meaningful combined shader test milestone only; no additional signing request while v2 is pending.
 
## 1. Exact inputs and contracts
* Flutter 3.50.3 engine `95122026668d749d712dbdb069255e7385e5029f`: [glyph_atlas.vert](https://github.com/flutter/flutter/blob/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/impeller/entity/shaders/glyph_atlas.vert) blob `75a8d2fa8a36148e3fdc63c9dd8ae06612e5467e`, [glyph_atlas.frag](https://github.com/flutter/flutter/blob/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/impeller/entity/shaders/glyph_atlas.frag) blob `19e7c055bbbc3af583851a7e73d6069166cf53b5`; [TextContents](https://github.com/flutter/flutter/blob/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/impeller/entity/contents/text_contents.cc) blob `5c46309c60aabf98af2c0160fad2607c3357b2d2` verifies FrameInfo, FragInfo, atlas sampler and ordinary nearest/no mip sampling.
* Exact original MSL + SPIR-V + reflection: [artifact 18292081518](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52874006116/artifacts/18292081518), ZIP SHA256 `3c67986e74ad28bb05a8c4fc194d11aee3508b7775987d81d4552d73f74ac24b`, select glyph_atlas.vert/frag metal and json, validate exact source provenance before packaging.
* Latest native legacy individual pair: [artifact 18327708251](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52962114546/artifacts/18327708251), ZIP `a3cbfa4885be54cd7fea6a0e9113dd81d1048e863f0917f0c58ce4eed885497c`. Fragment `glyph_atlas.frag.legacy.metallib` SHA `2d64c83abddcf3339801833f27c77b9bb3e3ce53f7224521152ae69b838ca845`; vertex `glyph_atlas.vert.legacy.metallib` SHA `a84e32cfc486acc508d09f2c85178c026a3697fa6fd1e46b507f1bf237d7488f`, vertex AIR SHA `d33d31ed1bc82d153aeaec76133266c93c016fec67a677075163b8814ddc2ea8`. Producer audit verifies vertex attribute0 UV float2, attribute1 position float2, output UV user(locn0), fragment input UV user(locn0). Host-equivalent fragment tests do not substitute for the following Metal runtime test.
* Existing v2 Runner.m exact `696a56b306636db0074293ec54fb4d4a9d0b8a22` at head `6e52c46a6a6bc3d2f940b52bd6b367800d6562d6`. It already handles MSL or metallib loading, makeInput/inputIntact guard, real render pipelines, command completion, pixel readback and report persistence. Its Clip/Solid layout is a different ABI and does **not** specialize function constants. Do not alter those prior gates.
 
| Stage | Exact entry and ABI |
|---|---|
| Vertex | `imp_glyph_atlas_vertex_main`, function type vertex=1; UV loc0 float2, position loc1 float2; FrameInfo at vertex buffer0, mat4 offset0 size64 align16; UV output user(locn0). |
| Fragment | `imp_glyph_atlas_fragment_main`, type fragment=2; float2 UV user(locn0), float/half color result color0; FragInfo fragment buffer0 size24 align8, is_color_glyph float at0, use_text_color float at4, text_color half4 at8, text_contrast float at16, pad20; texture0 and sampler0. |
| Function constant | Exact MSL private generated name `use_alpha_color_channel_tmp`, index0, Float (Metal MTLDataTypeFloat=3), optional/required=false. Absent value uses original default1.0; explicitly1.0 chooses sampled alpha, any other value chooses sampled red for monochrome branch. |
 
Use an explicit vertex stream slot1, stride16: attribute0 UV offset0 and attribute1 position offset8. Vertex buffer index comes from our descriptor, not from semantic metadata. Both attributes format Float2=29. Frame uniform bound to vertex buffer0.
 
## 2. Real sample and expected pixels
 
Use a shared, shader-read-only at the GPU `RGBA8Unorm` (70, **not SRGB**, not BGRA) 2x2 texture. Upload all four identical texels via actual `replaceRegion:mipmapLevel:withBytes:bytesPerRow:` with 8 B row stride. The size avoids single-row ambiguity and gives deterministic nearest sampling at UV (0.25, 0.25). The input byte values are:
 
* Primary A: R64 G17 B231 A192, exact [64,17,231,192] x4.
* Complementary B: R192 G17 B231 A64, exact [192,17,231,64] x4. This defeats a converter/pipeline that returned fixed constant color without sampling the input.
 
Fixed monochrome uniforms: is_color_glyph=0.0, use_text_color=0.0, half4 text_color=(1,1,1,1) encoded `0x3c00` for each component, text_contrast=1.0f, zero pad. This bypasses color-glyph/gamma branches. The original fragment computes all RGBA channels as the selected sample * white. No alpha blending, color conversion or render target premultiplication step. Half rounding of 64/255 is 0.2509765625, and 192/255 is 0.7529296875; RGBA8 roundtrip expects exact 64 or192. No automatic tolerance fallback.
 
| Variant freshly specialized | Primary texture, center RGBA | Complementary texture, center RGBA |
|---|---|---|
| Default **empty** MTLFunctionConstantValues | [192,192,192,192] | [64,64,64,64] |
| explicit Float1 at index0 | [192,192,192,192] | [64,64,64,64] |
| explicit Float0 at index0 | [64,64,64,64] | [192,192,192,192] |
| again explicit Float1 with new values object | [192,192,192,192] | [64,64,64,64] |
 
Per variant and texture control, allocate a new shared render-target-only RGBA8Unorm 64x64 destination, one render pass, sample count1, no depth/stencil, blending explicitly disabled, color write mask15, clear sentinel [17,29,53,255]. Use identity mvp and two triangles filling center square -0.5..+0.5 clip space, six vertices with constant UV (0.25, 0.25). Full viewport, exact center x/y16..47 = 1024 pixels must match the expected four channels, all 3072 exterior pixels must remain sentinel. Run no-draw clear control for each independent binary arm once to verify exact sentinel conversion. Use real nearest min/mag, NotMipmapped and ClampToEdge sampler and bind texture/sampler at fragment index0. Read only after command buffer completed status4.
 
Review guards: 32 destination readback bytes filled 0xA5 beyond image boundaries; 16 source readback guard bytes beyond the 16 actual texel bytes; all input buffer guards and payloads unchanged. After GPU completion, source texture readback must be byte-identical to the original texture, not destination. Count every decoded output pixel; also record distinct actual RGBA histogram, first mismatch (x,y,expected,actual), changed guard count and actual center pixel. Error or unsupported optional metadata is a reported failure for that arm, never a fallback.
 
## 3. Source integration sketch (not compiled)
 
The essential trap: Apple's [newFunctionWithName:](https://developer.apple.com/documentation/metal/mtllibrary/makefunction(name:)?language=objc) returns metadata-only unspecialized function for shaders with function constants. Query that first, assert the exact functionConstant dictionary entry, then always use [newFunctionWithName:constantValues:error:](https://developer.apple.com/documentation/metal/mtllibrary/makefunction(name:constantvalues:)?language=objc) to create a usable fragment, **including default** (empty values object).
 
Add exact public Objective-C declarations to the v2 declaration-only surface, not implementations:
 
```objc
@class MTLFunctionConstantValues, MTLFunctionConstant, MTLSamplerDescriptor;
@protocol MTLSamplerState;
@interface MTLFunctionConstantValues : NSObject
- (void)setConstantValue:(const void *)value type:(NSUInteger)type atIndex:(NSUInteger)index;
@end
@interface MTLFunctionConstant : NSObject
- (NSString *)name;
- (NSUInteger)type;
- (NSUInteger)index;
- (BOOL)required;
@end
// Extend existing MTLFunction: - (NSDictionary *)functionConstantsDictionary;
// Extend existing MTLLibrary:
// - (id<MTLFunction>)newFunctionWithName:(NSString *)name
//     constantValues:(MTLFunctionConstantValues *)values error:(NSError **)error;
// Extend MTLTexture:
// - (void)replaceRegion:(MTLRegion)region mipmapLevel:(NSUInteger)level
//     withBytes:(const void *)bytes bytesPerRow:(NSUInteger)bytesPerRow;
// Extend MTLRenderCommandEncoder:
// - (void)setFragmentTexture:(id<MTLTexture>)texture atIndex:(NSUInteger)index;
// - (void)setFragmentSamplerState:(id<MTLSamplerState>)state atIndex:(NSUInteger)index;
// Extend MTLDevice:
// - (id<MTLSamplerState>)newSamplerStateWithDescriptor:(MTLSamplerDescriptor *)descriptor;
// Actual MTLSamplerDescriptor setters: setMinFilter:, setMagFilter:,
// setMipFilter:, setSAddressMode:, setTAddressMode:, setNormalizedCoordinates:.
// Extend color attachment descriptor: - (void)setBlendingEnabled:(BOOL)value;
```
 
Use precise static layout and new function objects; verify API declarations and enum values in the future build exactly as done for v2:
 
```c
typedef struct { float uv[2], position[2]; } GlyphVertex;
typedef struct __attribute__((aligned(16))) { float mvp[16]; } GlyphFrameInfo;
typedef struct __attribute__((aligned(8))) {
  float is_color_glyph;
  float use_text_color;
  uint16_t text_color[4];
  float text_contrast;
  uint32_t padding;
} GlyphFragInfo;
_Static_assert(sizeof(GlyphVertex)==16 && __builtin_offsetof(GlyphVertex,position)==8,"vertex");
_Static_assert(sizeof(GlyphFrameInfo)==64 && _Alignof(GlyphFrameInfo)==16,"frame");
_Static_assert(sizeof(GlyphFragInfo)==24 && _Alignof(GlyphFragInfo)==8,"frag");
_Static_assert(__builtin_offsetof(GlyphFragInfo,text_color)==8 &&
               __builtin_offsetof(GlyphFragInfo,text_contrast)==16,"frag offsets");
const GlyphFragInfo mono={0,0,{0x3c00,0x3c00,0x3c00,0x3c00},1,0};
```
 
```objc
// Function-type/name and exact optional metadata must be checked, not guessed.
id<MTLFunction> info=[fragmentLibrary newFunctionWithName:entry];
NSDictionary *constants=[info functionConstantsDictionary];
MTLFunctionConstant *c=[constants objectForKey:@"use_alpha_color_channel_tmp"];
BOOL contract=info && [info functionType]==2 && [constants count]==1 &&
              [c index]==0 && [c type]==3 && ![c required] &&
              [[c name] isEqualToString:@"use_alpha_color_channel_tmp"];
// Abort only this arm on any metadata mismatch; record all actual values.
[info release];
for (NSUInteger variant=0;variant<4;variant++) {
  MTLFunctionConstantValues *values=[[MTLFunctionConstantValues alloc] init];
  float slot=(variant==2)?0.f:1.f;
  if(variant!=0) [values setConstantValue:&slot type:3 atIndex:0];
  NSError *error=nil;
  id<MTLFunction> specialized=[fragmentLibrary newFunctionWithName:entry constantValues:values error:&error];
  // [specialized functionType]==2 and reported empty constants dictionary.
  // Create fresh render pipeline descriptor, exact vertex layout, no blend.
  // Retain this independent pipeline to the end of the arm, draw A and B to
  // distinct destinations, check every RGBA byte and guard; report now.
  // Never substitute newFunctionWithName: or another library after failure.
  [specialized release];
  [values release];
}
```
 
## 4. Independent arms and reporting
 
1. Exact original generated MSL pair compiled with actual on-device Metal (runtime reference). Preserve source hashes. Four independently specialized variants, each actual sampled textures A/B. An original reference failure is a distinct blocker, not evidence of offline success or failure by itself.
2. Exact Linux legacy individual MTLB pair, verified archive/module names, bytes and SHA. Same four variants, same two inputs, no fallback. The pair may be verified before the final combined library.
3. When available as a meaningful next milestone, exact newly combined legacy MTLB containing the *same validated* vertex/fragment AIR bytes and specialized constant metadata. Verify actual combined library content and named entries; independent same gate. If combined FAIL, individual result remains an independently labeled diagnostic, not aggregate PASS.
4. Keep earlier compute/Clip/Solid v2 output and verdicts unchanged if integrating the new gate.
 
For each arm emit: package/artifact ID/byte SHA, device model/OS/Metal GPU, input source and output render format, actual library function names/types, optional slot ordinal/type/name/required, each variant value set or unset, new function/pipeline creation status+NSError, command completion/error, expected/actual center histogram, exact 1024/1024 center and 3072/3072 exterior, 32/32 destination guard and source guard, input payload/guard integrity, sample input bytes and source readback. End with independent per arm PASS/FAIL and `COMPLETE_GLYPH_ATLAS` (termination only, not aggregate PASS). Any failure remains a failure; never silently substitute pipelines, source bytes, or specializations. Report the two texture controls separately. This is only a standalone real-device Metal glyph shader specialization test and does not prove Flutter Engine initialization, full library coverage or iOS runtime.
 
Public source/API evidence: [Apple Metal function constant values](https://developer.apple.com/documentation/metal/mtlfunctionconstantvalues?language=objc), [setConstantValue](https://developer.apple.com/documentation/metal/mtlfunctionconstantvalues/setconstantvalue(_:type:index:)), [functionConstantsDictionary](https://developer.apple.com/documentation/metal/mtlfunction/functionconstantsdictionary?language=objc), [MTLFunctionConstant](https://developer.apple.com/documentation/metal/mtlfunctionconstant?language=objc), [texture upload](https://developer.apple.com/documentation/metal/mtltexture/replace(region:mipmaplevel:withbytes:bytesperrow:)?language=objc), [sampler binding](https://developer.apple.com/documentation/metal/mtlrendercommandencoder/setfragmentsamplerstate(_:index:)?language=objc), [pixel formats](https://developer.apple.com/documentation/metal/mtlpixelformat), exact numeric selector/enum corroboration from pinned public `gfx-rs/metal-rs` e47bc888d3837f85ea8b01c9e66ccf73236293b9: src/library.rs blob c6355dab1382e45dac7e6dc0fcbe6e907150d77c, src/argument.rs Float=3, src/sampler.rs blob c342426f24831c9a78e710c4b7383a5b12056b67, src/texture.rs blob 4081c672059d4de1e30a7dbf0dcde0bf029a8ff0, src/constants.rs blob 947616fb955cb81d088c4ac629a84b85a8297d65.
