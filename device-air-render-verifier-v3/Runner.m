// Standalone iPhoneOS native test: real public Foundation/UIKit/Metal ABI only.
// No Flutter engine/system implementation is linked or simulated.
typedef _Bool BOOL;
typedef unsigned long NSUInteger;
typedef long NSInteger;
typedef double CGFloat;
typedef unsigned int uint32_t;
typedef unsigned long long uint64_t;
typedef struct { CGFloat x,y; } CGPoint;
typedef struct { CGFloat width,height; } CGSize;
typedef struct { CGPoint origin; CGSize size; } CGRect;
typedef struct { NSUInteger width,height,depth; } MTLSize;
typedef struct { NSUInteger x,y,z; } MTLOrigin;
typedef struct { MTLOrigin origin; MTLSize size; } MTLRegion;
typedef struct { double red,green,blue,alpha; } MTLClearColor;
typedef struct { uint32_t numer,denom; } mach_timebase_info_data_t;
extern int mach_timebase_info(mach_timebase_info_data_t *);
extern uint64_t mach_absolute_time(void);
#define nil ((id)0)

__attribute__((objc_root_class)) @interface NSObject
+ (instancetype)alloc;
+ (instancetype)new;
+ (Class)class;
- (instancetype)init;
- (id)copy;
- (void)release;
- (void)performSelectorOnMainThread:(SEL)selector withObject:(id)object waitUntilDone:(BOOL)wait;
@end
@class NSString, NSError, NSArray, NSBundle, NSDictionary, NSNumber;
@interface NSData : NSObject
+ (instancetype)dataWithContentsOfFile:(NSString *)path;
- (NSUInteger)length;
- (const void *)bytes;
@end
// Public dispatch data API; NULL destructor requests a copy managed by dispatch.
typedef id dispatch_data_t;
typedef id dispatch_queue_t;
extern dispatch_queue_t dispatch_get_global_queue(long identifier, unsigned long flags);
extern dispatch_data_t dispatch_data_create(const void *buffer, NSUInteger size, dispatch_queue_t queue, void (^destructor)(void));
@interface NSString : NSObject
+ (instancetype)stringWithContentsOfFile:(NSString *)path encoding:(NSUInteger)encoding error:(NSError **)error;
- (NSString *)stringByAppendingPathComponent:(NSString *)path;
- (BOOL)isEqualToString:(NSString *)other;
- (BOOL)writeToFile:(NSString *)path atomically:(BOOL)atomic encoding:(NSUInteger)encoding error:(NSError **)error;
@end
@interface NSMutableString : NSString
+ (instancetype)string;
- (void)appendFormat:(NSString *)format, ...;
@end
@interface NSArray : NSObject
+ (instancetype)arrayWithContentsOfFile:(NSString *)path;
- (NSUInteger)count;
- (id)objectAtIndex:(NSUInteger)index;
- (BOOL)containsObject:(id)object;
@end
@interface NSDictionary : NSObject
- (id)objectForKey:(NSString *)key;
@end
@interface NSNumber : NSObject
- (NSUInteger)unsignedLongValue;
@end
@interface NSError : NSObject
- (NSString *)localizedDescription;
@end
@interface NSBundle : NSObject
+ (instancetype)mainBundle;
- (NSString *)bundlePath;
- (NSString *)pathForResource:(NSString *)name ofType:(NSString *)extension;
@end
@interface NSThread : NSObject
+ (void)detachNewThreadSelector:(SEL)selector toTarget:(id)target withObject:(id)object;
@end
extern NSString *NSHomeDirectory(void);
extern NSString *NSStringFromClass(Class);

@class UIWindowScene, UIScene, UISceneSession, UISceneConnectionOptions, UIView;
@interface UIResponder : NSObject
@end
@interface UIColor : NSObject
+ (instancetype)systemBackgroundColor;
+ (instancetype)labelColor;
@end
@interface UIFont : NSObject
+ (instancetype)monospacedSystemFontOfSize:(CGFloat)size weight:(CGFloat)weight;
@end
@interface UIView : UIResponder
- (CGRect)bounds;
- (void)addSubview:(UIView *)child;
- (void)setAutoresizingMask:(NSUInteger)mask;
- (void)setBackgroundColor:(UIColor *)color;
@end
@interface UITextView : UIView
- (instancetype)initWithFrame:(CGRect)frame;
- (void)setText:(NSString *)text;
- (void)setEditable:(BOOL)value;
- (void)setSelectable:(BOOL)value;
- (void)setFont:(UIFont *)font;
- (void)setTextColor:(UIColor *)color;
@end
@interface UIViewController : UIResponder
- (UIView *)view;
@end
@interface UIWindow : UIView
- (instancetype)initWithWindowScene:(UIWindowScene *)scene;
- (void)setRootViewController:(UIViewController *)controller;
- (void)makeKeyAndVisible;
@end
@interface UIDevice : NSObject
+ (instancetype)currentDevice;
- (NSString *)model;
- (NSString *)systemVersion;
@end
extern int UIApplicationMain(int argc, char **argv, NSString *principal, NSString *delegate);

@protocol MTLFunction
- (NSUInteger)functionType;
@end
@protocol MTLLibrary
- (NSArray *)functionNames;
- (id<MTLFunction>)newFunctionWithName:(NSString *)name;
@end
@protocol MTLBuffer
- (void *)contents;
@end
@protocol MTLComputePipelineState
@end
@protocol MTLRenderPipelineState
@end
@protocol MTLDepthStencilState
@end
@protocol MTLTexture
- (void)getBytes:(void *)pixelBytes bytesPerRow:(NSUInteger)bytesPerRow fromRegion:(MTLRegion)region mipmapLevel:(NSUInteger)level;
@end
@class MTLRenderPassDescriptor;
@protocol MTLRenderCommandEncoder
- (void)setRenderPipelineState:(id<MTLRenderPipelineState>)pipeline;
- (void)setDepthStencilState:(id<MTLDepthStencilState>)state;
- (void)setStencilReferenceValue:(uint32_t)value;
- (void)setVertexBuffer:(id<MTLBuffer>)buffer offset:(NSUInteger)offset atIndex:(NSUInteger)index;
- (void)setFragmentBuffer:(id<MTLBuffer>)buffer offset:(NSUInteger)offset atIndex:(NSUInteger)index;
- (void)drawPrimitives:(NSUInteger)type vertexStart:(NSUInteger)start vertexCount:(NSUInteger)count;
- (void)endEncoding;
@end
@protocol MTLComputeCommandEncoder
- (void)setComputePipelineState:(id<MTLComputePipelineState>)pipeline;
- (void)setBuffer:(id<MTLBuffer>)buffer offset:(NSUInteger)offset atIndex:(NSUInteger)index;
- (void)dispatchThreads:(MTLSize)grid threadsPerThreadgroup:(MTLSize)groups;
- (void)dispatchThreadgroups:(MTLSize)groups threadsPerThreadgroup:(MTLSize)threads;
- (void)endEncoding;
@end
@protocol MTLCommandBuffer
- (id<MTLComputeCommandEncoder>)computeCommandEncoder;
- (id<MTLRenderCommandEncoder>)renderCommandEncoderWithDescriptor:(MTLRenderPassDescriptor *)descriptor;
- (void)commit;
- (void)waitUntilCompleted;
- (NSUInteger)status;
- (NSError *)error;
@end
@protocol MTLCommandQueue
- (id<MTLCommandBuffer>)commandBuffer;
@end
@interface MTLRenderPipelineColorAttachmentDescriptor : NSObject
- (void)setPixelFormat:(NSUInteger)format;
- (void)setWriteMask:(NSUInteger)mask;
@end
@interface MTLRenderPipelineColorAttachmentDescriptorArray : NSObject
- (MTLRenderPipelineColorAttachmentDescriptor *)objectAtIndexedSubscript:(NSUInteger)index;
@end
@interface MTLVertexAttributeDescriptor : NSObject
- (void)setFormat:(NSUInteger)format;
- (void)setOffset:(NSUInteger)offset;
- (void)setBufferIndex:(NSUInteger)index;
@end
@interface MTLVertexAttributeDescriptorArray : NSObject
- (MTLVertexAttributeDescriptor *)objectAtIndexedSubscript:(NSUInteger)index;
@end
@interface MTLVertexBufferLayoutDescriptor : NSObject
- (void)setStride:(NSUInteger)stride;
- (void)setStepFunction:(NSUInteger)step;
- (void)setStepRate:(NSUInteger)rate;
@end
@interface MTLVertexBufferLayoutDescriptorArray : NSObject
- (MTLVertexBufferLayoutDescriptor *)objectAtIndexedSubscript:(NSUInteger)index;
@end
@interface MTLVertexDescriptor : NSObject
+ (instancetype)vertexDescriptor;
- (MTLVertexAttributeDescriptorArray *)attributes;
- (MTLVertexBufferLayoutDescriptorArray *)layouts;
@end
@interface MTLRenderPipelineDescriptor : NSObject
- (void)setVertexFunction:(id<MTLFunction>)function;
- (void)setFragmentFunction:(id<MTLFunction>)function;
- (void)setVertexDescriptor:(MTLVertexDescriptor *)descriptor;
- (MTLRenderPipelineColorAttachmentDescriptorArray *)colorAttachments;
- (void)setDepthAttachmentPixelFormat:(NSUInteger)format;
- (void)setStencilAttachmentPixelFormat:(NSUInteger)format;
@end
@interface MTLTextureDescriptor : NSObject
+ (instancetype)texture2DDescriptorWithPixelFormat:(NSUInteger)format width:(NSUInteger)width height:(NSUInteger)height mipmapped:(BOOL)mipmapped;
- (void)setUsage:(NSUInteger)usage;
- (void)setStorageMode:(NSUInteger)mode;
@end
@interface MTLStencilDescriptor : NSObject
- (void)setStencilCompareFunction:(NSUInteger)function;
- (void)setStencilFailureOperation:(NSUInteger)operation;
- (void)setDepthFailureOperation:(NSUInteger)operation;
- (void)setDepthStencilPassOperation:(NSUInteger)operation;
- (void)setReadMask:(uint32_t)mask;
- (void)setWriteMask:(uint32_t)mask;
@end
@interface MTLDepthStencilDescriptor : NSObject
- (void)setDepthCompareFunction:(NSUInteger)function;
- (void)setDepthWriteEnabled:(BOOL)value;
- (void)setFrontFaceStencil:(MTLStencilDescriptor *)descriptor;
- (void)setBackFaceStencil:(MTLStencilDescriptor *)descriptor;
@end
@interface MTLRenderPassAttachmentDescriptor : NSObject
- (void)setTexture:(id<MTLTexture>)texture;
- (void)setLoadAction:(NSUInteger)action;
- (void)setStoreAction:(NSUInteger)action;
@end
@interface MTLRenderPassColorAttachmentDescriptor : MTLRenderPassAttachmentDescriptor
- (void)setClearColor:(MTLClearColor)value;
@end
@interface MTLRenderPassDepthAttachmentDescriptor : MTLRenderPassAttachmentDescriptor
- (void)setClearDepth:(double)value;
@end
@interface MTLRenderPassStencilAttachmentDescriptor : MTLRenderPassAttachmentDescriptor
- (void)setClearStencil:(uint32_t)value;
@end
@interface MTLRenderPassColorAttachmentDescriptorArray : NSObject
- (MTLRenderPassColorAttachmentDescriptor *)objectAtIndexedSubscript:(NSUInteger)index;
@end
@interface MTLRenderPassDescriptor : NSObject
+ (instancetype)renderPassDescriptor;
- (MTLRenderPassColorAttachmentDescriptorArray *)colorAttachments;
- (MTLRenderPassDepthAttachmentDescriptor *)depthAttachment;
- (MTLRenderPassStencilAttachmentDescriptor *)stencilAttachment;
@end
@protocol MTLDevice
- (NSString *)name;
- (id<MTLLibrary>)newLibraryWithSource:(NSString *)source options:(id)options error:(NSError **)error;
- (id<MTLLibrary>)newLibraryWithData:(dispatch_data_t)data error:(NSError **)error;
- (id<MTLComputePipelineState>)newComputePipelineStateWithFunction:(id<MTLFunction>)function error:(NSError **)error;
- (id<MTLRenderPipelineState>)newRenderPipelineStateWithDescriptor:(MTLRenderPipelineDescriptor *)descriptor error:(NSError **)error;
- (id<MTLCommandQueue>)newCommandQueue;
- (id<MTLBuffer>)newBufferWithLength:(NSUInteger)length options:(NSUInteger)options;
- (id<MTLTexture>)newTextureWithDescriptor:(MTLTextureDescriptor *)descriptor;
- (id<MTLDepthStencilState>)newDepthStencilStateWithDescriptor:(MTLDepthStencilDescriptor *)descriptor;
@end
extern id<MTLDevice> MTLCreateSystemDefaultDevice(void);

static NSString *ErrorText(NSError *error) {
  NSString *message = [error localizedDescription];
  return message ? message : @"No NSError returned";
}
static void Present(UITextView *view, NSMutableString *report) {
  NSString *immutable = [report copy];
  // Persist progress after each shader so a killed process leaves diagnostics.
  NSString *path=[NSHomeDirectory() stringByAppendingPathComponent:@"Documents/air-report.txt"];
  [immutable writeToFile:path atomically:1 encoding:4 error:0];
  // UIKit changes only occur on the main thread. The worker waits for
  // delivery before releasing this independent immutable report snapshot.
  [view performSelectorOnMainThread:@selector(setText:) withObject:immutable waitUntilDone:1];
  [immutable release];
}
static void SaveAndPresent(UITextView *view, NSMutableString *report) {
  NSString *path = [NSHomeDirectory() stringByAppendingPathComponent:@"Documents/air-report.txt"];
  NSError *error = nil;
  BOOL saved = [report writeToFile:path atomically:1 encoding:4 error:&error];
  [report appendFormat:@"[%@] Local report (Documents/air-report.txt): %@\n",
      saved ? @"PASS" : @"FAIL", saved ? @"saved" : ErrorText(error)];
  Present(view,report);
}

static void ComputeControl(id<MTLDevice> device, NSMutableString *report) {
  NSError *error=nil;
  NSString *source=@"#include <metal_stdlib>\nusing namespace metal;\nkernel void lab_control(device uint *out [[buffer(0)]], uint id [[thread_position_in_grid]]) { out[id] = 0x1234abcd; }\n";
  id<MTLLibrary> lib=[device newLibraryWithSource:source options:nil error:&error];
  if (!lib) {
    [report appendFormat:@"[FAIL] Independent MSL GPU control compile: %@\n",ErrorText(error)];
    return;
  }
  id<MTLFunction> f=[lib newFunctionWithName:@"lab_control"];
  error=nil;
  id<MTLComputePipelineState> pipe=f?[device newComputePipelineStateWithFunction:f error:&error]:nil;
  id<MTLBuffer> buf=[device newBufferWithLength:sizeof(uint32_t) options:0];
  id<MTLCommandQueue> queue=[device newCommandQueue];
  uint32_t *value=buf?[buf contents]:0;
  if (!pipe || !value || !queue) {
    [report appendFormat:@"[FAIL] Independent MSL GPU control setup: %@\n",ErrorText(error)];
    return;
  }
  *value=0;
  id<MTLCommandBuffer> cmd=[queue commandBuffer];
  id<MTLComputeCommandEncoder> enc=[cmd computeCommandEncoder];
  if (!enc) {
    [report appendFormat:@"[FAIL] MSL GPU control encoder not available.\n"]; return;
  }
  [enc setComputePipelineState:pipe];
  [enc setBuffer:buf offset:0 atIndex:0];
  MTLSize one={1,1,1};
  [enc dispatchThreads:one threadsPerThreadgroup:one];
  [enc endEncoding]; [cmd commit]; [cmd waitUntilCompleted];
  BOOL ok=[cmd status]==4 && *value==0x1234abcdU;
  [report appendFormat:@"[%@] Independent MSL GPU compute: status=%lu data=0x%08x error=%@\n",
    ok?@"PASS":@"FAIL",[cmd status],*value,ErrorText([cmd error])];
}

static BOOL Readback(id<MTLDevice> device, id<MTLFunction> function, MTLSize tg, MTLSize local,
                     NSString *label, NSMutableString *report) {
  NSUInteger count=tg.width*tg.height*tg.depth*local.width*local.height*local.depth;
  const NSUInteger guard=8;
  NSError *error=nil;
  id<MTLComputePipelineState> pipe=function?[device newComputePipelineStateWithFunction:function error:&error]:nil;
  id<MTLBuffer> buf=[device newBufferWithLength:(count+guard)*sizeof(uint32_t) options:0];
  id<MTLCommandQueue> queue=[device newCommandQueue];
  uint32_t *data=buf?[buf contents]:0;
  if (!pipe || !data || !queue) {
    [report appendFormat:@"[FAIL] %@ pipeline/buffer setup: %@\n",label,ErrorText(error)]; return 0;
  }
  for (NSUInteger i=0;i<count+guard;i++) data[i]=0xdeadbeefU;
  id<MTLCommandBuffer> cmd=[queue commandBuffer];
  id<MTLComputeCommandEncoder> enc=[cmd computeCommandEncoder];
  if (!enc) { [report appendFormat:@"[FAIL] %@ command encoder nil\n",label];return 0; }
  [enc setComputePipelineState:pipe]; [enc setBuffer:buf offset:0 atIndex:0];
  [enc dispatchThreadgroups:tg threadsPerThreadgroup:local];
  [enc endEncoding];[cmd commit];[cmd waitUntilCompleted];
  NSUInteger mismatch=0,guardBad=0,first=count;
  for (NSUInteger i=0;i<count;i++) if (data[i]!=(uint32_t)i) { if(!mismatch) first=i; mismatch++; }
  for (NSUInteger i=count;i<count+guard;i++) if(data[i]!=0xdeadbeefU) guardBad++;
  BOOL ok=[cmd status]==4 && mismatch==0 && guardBad==0;
  [report appendFormat:@"[%@] %@: %lu/%lu correct, guard %lu/%lu, first mismatch %lu, command status %lu, error %@\n",
     ok?@"PASS":@"FAIL",label,count-mismatch,count,guard-guardBad,guard,first,[cmd status],ErrorText([cmd error])];
  [(id)pipe release];[(id)buf release];[(id)queue release];
  return ok;
}
static id<MTLLibrary> LoadOffline(id<MTLDevice> device, NSString *path, NSString *entry, NSUInteger stage,
                                  NSMutableString *report) {
  NSData *bytes=[NSData dataWithContentsOfFile:path];
  if(!bytes || ![bytes length]) { [report appendFormat:@"[FAIL] Offline file not readable: %@\n",path];return nil; }
  dispatch_queue_t q=dispatch_get_global_queue(0,0);
  dispatch_data_t d=dispatch_data_create([bytes bytes],[bytes length],q,0);
  if(!d) { [report appendFormat:@"[FAIL] Cannot allocate dispatch data for %@\n",path];return nil; }
  NSError *error=nil;
  // This path loads only the precompiled AIR/MTLB bytes, never compiles fallback MSL.
  id<MTLLibrary> lib=[device newLibraryWithData:d error:&error];
  [(id)d release];
  if(!lib) { [report appendFormat:@"[FAIL] newLibraryWithData %@: %@\n",entry,ErrorText(error)];return nil; }
  id<MTLFunction> f=[lib newFunctionWithName:entry];
  BOOL ok=f && [f functionType]==stage && [[lib functionNames] containsObject:entry];
  [report appendFormat:@"[%@] newLibraryWithData %@: %lu bytes, exact stage %lu, exports %@ (%@)\n",
      ok?@"PASS":@"FAIL",entry,[bytes length],f?[f functionType]:0,[lib functionNames],ErrorText(error)];
  [(id)f release];
  if(!ok) { [(id)lib release];return nil; }
  return lib;
}

// Public Metal API selectors and numeric enums independently cross-checked
// against gfx-rs/metal-rs e47bc888d3837f85ea8b01c9e66ccf73236293b9
// and developer.apple.com/documentation/metal. No SDK or system implementation.
static id<MTLRenderPipelineState> MakeRenderPipeline(
    id<MTLDevice> device,id<MTLFunction> vertex,id<MTLFunction> fragment,
    BOOL clip,NSString *label,NSMutableString *report) {
  if (!vertex || !fragment || [vertex functionType]!=1 || [fragment functionType]!=2) {
    [report appendFormat:@"[REJECT] %@ missing/wrong stage; no Metal draw attempted.\n",label];
    return nil;
  }
  MTLVertexDescriptor *layout=[MTLVertexDescriptor vertexDescriptor];
  MTLVertexAttributeDescriptor *attribute=[[layout attributes] objectAtIndexedSubscript:0];
  [attribute setFormat:29]; // MTLVertexFormatFloat2, exact reflected location0
  [attribute setOffset:0];[attribute setBufferIndex:30];
  MTLVertexBufferLayoutDescriptor *buffer=[[layout layouts] objectAtIndexedSubscript:30];
  [buffer setStride:8];[buffer setStepFunction:1];[buffer setStepRate:1];
  MTLRenderPipelineDescriptor *desc=[[MTLRenderPipelineDescriptor alloc] init];
  [desc setVertexFunction:vertex];[desc setFragmentFunction:fragment];[desc setVertexDescriptor:layout];
  MTLRenderPipelineColorAttachmentDescriptor *color=[[desc colorAttachments] objectAtIndexedSubscript:0];
  [color setPixelFormat:70]; // RGBA8Unorm
  [color setWriteMask:clip?0:15]; // clip.frag is void; stencil/depth only
  [desc setDepthAttachmentPixelFormat:260];[desc setStencilAttachmentPixelFormat:260]; // Depth32Float_Stencil8
  NSError *error=nil;
  id<MTLRenderPipelineState> p=[device newRenderPipelineStateWithDescriptor:desc error:&error];
  [report appendFormat:@"[%@] %@ actual GPU pipeline creation: %@\n",p?@"PASS":@"FAIL",label,error?ErrorText(error):@"No error"];
  [desc release];return p;
}
static id<MTLDepthStencilState> DepthStencil(id<MTLDevice> device,BOOL clip) {
  MTLStencilDescriptor *stencil=[[MTLStencilDescriptor alloc] init];
  [stencil setStencilCompareFunction:clip?7:2]; // Always / Equal
  [stencil setStencilFailureOperation:0];[stencil setDepthFailureOperation:0]; // Keep
  [stencil setDepthStencilPassOperation:clip?2:0]; // Replace / Keep
  [stencil setReadMask:0xff];[stencil setWriteMask:clip?0xff:0];
  MTLDepthStencilDescriptor *d=[[MTLDepthStencilDescriptor alloc] init];
  [d setDepthCompareFunction:clip?1:7]; // Less / Always
  [d setDepthWriteEnabled:0];[d setFrontFaceStencil:stencil];[d setBackFaceStencil:stencil];
  id<MTLDepthStencilState> state=[device newDepthStencilStateWithDescriptor:d];
  [d release];[stencil release];return state;
}
static id<MTLBuffer> MakeInput(id<MTLDevice> device,const void *input,NSUInteger bytes) {
  id<MTLBuffer> b=[device newBufferWithLength:bytes+16 options:0];
  unsigned char *p=b?[b contents]:0;const unsigned char *src=input;
  if(!p){[(id)b release];return nil;}
  for(NSUInteger i=0;i<bytes;i++)p[i]=src[i];
  for(NSUInteger i=bytes;i<bytes+16;i++)p[i]=0xA5;
  return b;
}
static BOOL InputIntact(id<MTLBuffer> b,const void *input,NSUInteger bytes) {
  const unsigned char *p=b?[b contents]:0;const unsigned char *src=input;
  if(!p)return 0;
  for(NSUInteger i=0;i<bytes;i++)if(p[i]!=src[i])return 0;
  for(NSUInteger i=bytes;i<bytes+16;i++)if(p[i]!=0xA5)return 0;
  return 1;
}
static void Matrix(float *m,float xy,float w) {
  for(NSUInteger i=0;i<32;i++)m[i]=0;
  m[0]=xy;m[5]=xy;m[10]=1;m[15]=w;
}
// One actual offscreen render pass: clip shader writes stencil only if the
// computed depth passes; solid-fill shader paints full quad only where stencil=1.
static BOOL DrawClipped(id<MTLDevice> device,id<MTLRenderPipelineState> clip,
    id<MTLRenderPipelineState> solid,id<MTLDepthStencilState> clipState,
    id<MTLDepthStencilState> solidState,float w,float depth,BOOL expectCenter,
    NSString *label,NSMutableString *report) {
  enum { WIDTH=64,HEIGHT=64,PIXELS=WIDTH*HEIGHT,RGBA_BYTES=PIXELS*4,GUARD=32 };
  // No vertex fallback: original original clipped square and full-screen quad.
  const float square[12]={-.5f,-.5f,.5f,-.5f,-.5f,.5f,-.5f,.5f,.5f,-.5f,.5f,.5f};
  const float fullscreen[12]={-1,-1,1,-1,-1,1,-1,1,1,-1,1,1};
  float clipFrame[32],solidFrame[32];Matrix(clipFrame,w,w);Matrix(solidFrame,1,1);
  clipFrame[16]=depth; // actual reflected offset64; 128-byte host padded FrameInfo
  const float red[4]={1,0,0,1};
  id<MTLBuffer> cv=MakeInput(device,square,sizeof(square)),sv=MakeInput(device,fullscreen,sizeof(fullscreen));
  id<MTLBuffer> cu=MakeInput(device,clipFrame,sizeof(clipFrame)),su=MakeInput(device,solidFrame,sizeof(solidFrame));
  id<MTLBuffer> fu=MakeInput(device,red,sizeof(red));
  MTLTextureDescriptor *cd=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:70 width:WIDTH height:HEIGHT mipmapped:0];
  [cd setUsage:4];[cd setStorageMode:0]; // render target, shared iOS texture
  id<MTLTexture> color=[device newTextureWithDescriptor:cd];
  MTLTextureDescriptor *dd=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:260 width:WIDTH height:HEIGHT mipmapped:0];
  [dd setUsage:4];[dd setStorageMode:2]; // private depth/stencil texture
  id<MTLTexture> ds=[device newTextureWithDescriptor:dd];
  id<MTLCommandQueue> queue=[device newCommandQueue];
  BOOL ok=0;
  if(!cv||!sv||!cu||!su||!fu||!color||!ds||!queue||!clip||!solid||!clipState||!solidState) {
    [report appendFormat:@"[FAIL] %@ offscreen resource setup\n",label];
    goto done;
  }
  MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
  MTLRenderPassColorAttachmentDescriptor *ca=[[pass colorAttachments] objectAtIndexedSubscript:0];
  [ca setTexture:color];[ca setLoadAction:2];[ca setStoreAction:1];[ca setClearColor:(MTLClearColor){0,0,0,1}];
  MTLRenderPassDepthAttachmentDescriptor *da=[pass depthAttachment];
  [da setTexture:ds];[da setLoadAction:2];[da setStoreAction:0];[da setClearDepth:.5];
  MTLRenderPassStencilAttachmentDescriptor *sa=[pass stencilAttachment];
  [sa setTexture:ds];[sa setLoadAction:2];[sa setStoreAction:0];[sa setClearStencil:0];
  id<MTLCommandBuffer> cmd=[queue commandBuffer];
  id<MTLRenderCommandEncoder> encoder=[cmd renderCommandEncoderWithDescriptor:pass];
  if(!encoder){[report appendFormat:@"[FAIL] %@ render encoder unavailable\n",label];goto done;}
  [encoder setRenderPipelineState:clip];[encoder setDepthStencilState:clipState];[encoder setStencilReferenceValue:1];
  [encoder setVertexBuffer:cu offset:0 atIndex:0];[encoder setVertexBuffer:cv offset:0 atIndex:30];
  [encoder drawPrimitives:3 vertexStart:0 vertexCount:6]; // triangles
  [encoder setRenderPipelineState:solid];[encoder setDepthStencilState:solidState];[encoder setStencilReferenceValue:1];
  [encoder setVertexBuffer:su offset:0 atIndex:0];[encoder setVertexBuffer:sv offset:0 atIndex:30];
  [encoder setFragmentBuffer:fu offset:0 atIndex:0];[encoder drawPrimitives:3 vertexStart:0 vertexCount:6];
  [encoder endEncoding];[cmd commit];[cmd waitUntilCompleted];
  if([cmd status]!=4){[report appendFormat:@"[FAIL] %@ GPU command status %lu: %@\n",label,[cmd status],ErrorText([cmd error])];goto done;}
  unsigned char image[RGBA_BYTES+GUARD];for(NSUInteger i=0;i<sizeof(image);i++)image[i]=0xA5;
  MTLRegion region={{0,0,0},{WIDTH,HEIGHT,1}};
  [color getBytes:image bytesPerRow:WIDTH*4 fromRegion:region mipmapLevel:0];
  NSUInteger mismatch=0,redCount=0,guardGood=0;
  for(NSUInteger y=0;y<HEIGHT;y++)for(NSUInteger x=0;x<WIDTH;x++){
    NSUInteger i=(y*WIDTH+x)*4;
    BOOL shouldRed=expectCenter && x>=16 && x<48 && y>=16 && y<48;
    BOOL isRed=image[i]==255 && image[i+1]==0 && image[i+2]==0 && image[i+3]==255;
    BOOL isBlack=image[i]==0 && image[i+1]==0 && image[i+2]==0 && image[i+3]==255;
    if(isRed)redCount++;
    if(shouldRed?!isRed:!isBlack)mismatch++;
  }
  for(NSUInteger i=RGBA_BYTES;i<sizeof(image);i++)if(image[i]==0xA5)guardGood++;
  BOOL inputs=InputIntact(cv,square,sizeof(square))&&InputIntact(sv,fullscreen,sizeof(fullscreen))&&
    InputIntact(cu,clipFrame,sizeof(clipFrame))&&InputIntact(su,solidFrame,sizeof(solidFrame))&&InputIntact(fu,red,sizeof(red));
  ok=mismatch==0 && redCount==(expectCenter?1024:0) && guardGood==GUARD && inputs;
  [report appendFormat:@"[%@] %@ w=%.2f depth=%.2f: %lu/4096 exact pixels, red=%lu expected=%u, guards %lu/32, five input buffers %@, GPU completed status=%lu.\n",
    ok?@"PASS":@"FAIL",label,w,depth,(NSUInteger)(PIXELS-mismatch),redCount,expectCenter?1024U:0U,guardGood,inputs?@"intact":@"MODIFIED",[cmd status]];
done:
  [(id)cv release];[(id)sv release];[(id)cu release];[(id)su release];[(id)fu release];[(id)color release];[(id)ds release];[(id)queue release];
  return ok;
}
// Legacy combined library inventory is checked exactly once, with no fallback
// to other libraries. All ten source-derived entries must exist with real stage types.
static id<MTLLibrary> LoadLegacyCombined(id<MTLDevice> device,NSString *root,NSArray *manifest,NSMutableString *report) {
  if([manifest count]!=10){[report appendFormat:@"[FAIL] Legacy manifest must contain 10 entries.\n"];return nil;}
  NSDictionary *first=[manifest objectAtIndex:0];
  NSString *entry=[first objectForKey:@"entrypoint"];
  NSUInteger stage=[(NSNumber *)[first objectForKey:@"stage"] unsignedLongValue];
  id<MTLLibrary> lib=LoadOffline(device,[root stringByAppendingPathComponent:[first objectForKey:@"combined"]],entry,stage,report);
  if(!lib)return nil;
  NSArray *actual=[lib functionNames];
  BOOL exact=[actual count]==10;
  for(NSUInteger i=0;i<[manifest count];i++){
    NSDictionary *row=[manifest objectAtIndex:i];NSString *name=[row objectForKey:@"entrypoint"];
    NSUInteger expected=[(NSNumber *)[row objectForKey:@"stage"] unsignedLongValue];
    id<MTLFunction> f=[lib newFunctionWithName:name];
    BOOL ok=f && [actual containsObject:name] && [f functionType]==expected;
    [report appendFormat:@"[%@] Legacy combined exact entry %@ type=%lu expected=%lu\n",ok?@"PASS":@"FAIL",name,f?[f functionType]:0,expected];
    exact=exact&&ok;[(id)f release];
  }
  [report appendFormat:@"[%@] Legacy combined library exact inventory: %lu/10 exports.\n",exact?@"PASS":@"FAIL",[actual count]];
  if(!exact){[(id)lib release];return nil;}
  return lib;
}
static BOOL AuditLegacyIndividual(id<MTLDevice> device,NSString *root,NSArray *manifest,NSMutableString *report) {
  if([manifest count]!=10)return 0;
  NSUInteger accepted=0;
  for(NSUInteger i=0;i<[manifest count];i++){
    NSDictionary *row=[manifest objectAtIndex:i];NSString *name=[row objectForKey:@"entrypoint"];
    NSUInteger expected=[(NSNumber *)[row objectForKey:@"stage"] unsignedLongValue];
    id<MTLLibrary> lib=LoadOffline(device,[root stringByAppendingPathComponent:[row objectForKey:@"metallib"]],name,expected,report);
    BOOL ok=lib && [[lib functionNames] count]==1;
    [report appendFormat:@"[%@] Legacy individual exact one-entry %@\n",ok?@"PASS":@"FAIL",name];
    if(ok)accepted++;
    [(id)lib release];
  }
  [report appendFormat:@"[%@] Legacy individual diagnostic inventory %lu/10.\n",accepted==10?@"PASS":@"FAIL",accepted];
  return accepted==10;
}
static id<MTLFunction> RenderFunction(id<MTLDevice> device,NSString *root,NSDictionary *row,
    NSUInteger mode,id<MTLLibrary> shared,NSMutableString *report) {
  NSString *entry=[row objectForKey:@"entrypoint"];
  NSUInteger stage=[(NSNumber *)[row objectForKey:@"stage"] unsignedLongValue];
  id<MTLLibrary> lib=nil;
  if(mode==2) {
    // A failed combined load MUST NOT use individual or MSL files.
    if(!shared)return nil;
    id<MTLFunction> f=[shared newFunctionWithName:entry];
    if(!f||[f functionType]!=stage){[(id)f release];return nil;}
    return f;
  }
  if(mode!=0) {
    lib=LoadOffline(device,[root stringByAppendingPathComponent:[row objectForKey:@"metallib"]],entry,stage,report);
  } else {
    NSError *error=nil;
    NSString *source=[NSString stringWithContentsOfFile:[root stringByAppendingPathComponent:[row objectForKey:@"msl"]] encoding:4 error:&error];
    if(source)lib=[device newLibraryWithSource:source options:nil error:&error];
    [report appendFormat:@"[%@] Exact original MSL reference %@: %@\n",lib?@"PASS":@"FAIL",entry,error?ErrorText(error):@"No error"];
  }
  if(!lib)return nil;
  id<MTLFunction> f=[lib newFunctionWithName:entry];[(id)lib release];
  if(!f||[f functionType]!=stage){[(id)f release];return nil;}
  return f;
}
static BOOL RenderGate(id<MTLDevice> device,NSString *root,NSArray *manifest,
    NSUInteger mode,NSMutableString *report,UITextView *view) {
  BOOL offline=mode!=0;
  NSDictionary *rows[4]={nil,nil,nil,nil};
  for(NSUInteger i=0;i<[manifest count];i++){
    NSDictionary *r=[manifest objectAtIndex:i];NSString *n=[r objectForKey:@"shader"];
    if([n isEqualToString:@"clip.vert"])rows[0]=r;
    else if([n isEqualToString:@"clip.frag"])rows[1]=r;
    else if([n isEqualToString:@"solid_fill.vert"])rows[2]=r;
    else if([n isEqualToString:@"solid_fill.frag"])rows[3]=r;
  }
  for(NSUInteger i=0;i<4;i++)if(!rows[i])return 0;
  NSString *label=mode==0?@"Original runtime MSL":mode==1?@"Linux iOS18 individual offline":mode==2?@"Linux legacy combined 10-entry offline":@"Legacy individual diagnostic";
  BOOL inventoryOK=1;
  id<MTLLibrary> shared=nil;
  if(mode==2){shared=LoadLegacyCombined(device,root,manifest,report);inventoryOK=shared!=nil;}
  else if(mode==3)inventoryOK=AuditLegacyIndividual(device,root,manifest,report);
  [report appendFormat:@"\n=== %@ clip + solid-fill ===\n",label];Present(view,report);
  id<MTLFunction> cv=RenderFunction(device,root,rows[0],mode,shared,report);
  id<MTLFunction> cf=RenderFunction(device,root,rows[1],mode,shared,report);
  id<MTLFunction> sv=RenderFunction(device,root,rows[2],mode,shared,report);
  id<MTLFunction> sf=RenderFunction(device,root,rows[3],mode,shared,report);
  Present(view,report);
  id<MTLRenderPipelineState> cp=MakeRenderPipeline(device,cv,cf,1,@"Clip vertex + fragment",report);Present(view,report);
  id<MTLRenderPipelineState> sp=MakeRenderPipeline(device,sv,sf,0,@"Solid fill vertex + fragment",report);Present(view,report);
  // Metal allows intentionally fragmentless depth-only pipelines; the negative
  // separately checks the required-stage gate, not a claim that Metal rejects every
  // fragmentless descriptor. A missing entry is fetched from the actual library.
  BOOL negative=0;
  if(offline && cv && cf){
    id<MTLLibrary> nlib=mode==2?shared:LoadOffline(device,[root stringByAppendingPathComponent:[rows[0] objectForKey:@"metallib"]],
      [rows[0] objectForKey:@"entrypoint"],1,report);
    id<MTLFunction> missing=nlib?[nlib newFunctionWithName:@"imp_lab_intentionally_missing_vertex"]:nil;
    id<MTLRenderPipelineState> refused=MakeRenderPipeline(device,missing,cf,1,@"Intentional missing vertex-stage negative",report);
    negative=nlib && !missing && !refused;
    [report appendFormat:@"[%@] Missing-entry / required-stage gate; no fallback and no draw.\n",negative?@"PASS":@"FAIL"];
    [(id)refused release];[(id)missing release];if(mode!=2)[(id)nlib release];
  } else if(!offline) negative=1;
  id<MTLDepthStencilState> cs=DepthStencil(device,1),ss=DepthStencil(device,0);
  BOOL passA=0,passB=0,passC=0;
  if(cp&&sp&&cs&&ss){
    [report appendFormat:@"Starting draw w=2 depth=.25\n"];Present(view,report);
    passA=DrawClipped(device,cp,sp,cs,ss,2,.25f,1,label,report);Present(view,report);
    [report appendFormat:@"Starting depth-rejection draw w=2 depth=.75\n"];Present(view,report);
    passB=DrawClipped(device,cp,sp,cs,ss,2,.75f,0,label,report);Present(view,report);
    [report appendFormat:@"Starting draw w=.5 depth=.25\n"];Present(view,report);
    passC=DrawClipped(device,cp,sp,cs,ss,.5f,.25f,1,label,report);Present(view,report);
  } else [report appendFormat:@"[SKIP] %@ actual draw: required pipeline/state unavailable.\n",label];
  BOOL ok=inventoryOK&&cp&&sp&&negative&&passA&&passB&&passC;
  [report appendFormat:@"[%@] %@ pipeline pair + three clipped-solid-fill pixel/depth cases.\n",ok?@"PASS":@"FAIL",label];
  [(id)cv release];[(id)cf release];[(id)sv release];[(id)sf release];[(id)cp release];[(id)sp release];[(id)cs release];[(id)ss release];[(id)shared release];
  return ok;
}
static BOOL TestComputeRow(id<MTLDevice> device, NSString *root, NSDictionary *row, NSMutableString *report) {
  NSString *entry=[row objectForKey:@"entrypoint"];
  NSString *path=[root stringByAppendingPathComponent:[row objectForKey:@"metallib"]];
  NSString *mslpath=[root stringByAppendingPathComponent:[row objectForKey:@"msl"]];
  NSUInteger variant=[(NSNumber *)[row objectForKey:@"variant"] unsignedLongValue];
  MTLSize group=variant==1?(MTLSize){2,1,1}:(MTLSize){2,3,2};
  MTLSize local=variant==1?(MTLSize){32,1,1}:(MTLSize){2,3,4};
  [report appendFormat:@"\n%@\nExpected original GPU values: each flat index at its own offset.\n",entry];
  NSError *error=nil;
  NSString *source=[NSString stringWithContentsOfFile:mslpath encoding:4 error:&error];
  id<MTLLibrary> reference=source?[device newLibraryWithSource:source options:nil error:&error]:nil;
  BOOL referenceOK=0;
  if(reference) {
    id<MTLFunction> ref=[reference newFunctionWithName:entry];
    referenceOK=ref && [ref functionType]==3 && Readback(device,ref,group,local,@"Exact MSL reference",report);
    [(id)ref release]; [(id)reference release];
  } else [report appendFormat:@"[FAIL] Exact MSL reference compilation: %@\n",ErrorText(error)];
  id<MTLLibrary> lib=LoadOffline(device,path,entry,3,report);
  BOOL offlineOK=0;
  if(lib) {
    id<MTLFunction> function=[lib newFunctionWithName:entry];
    offlineOK=Readback(device,function,group,local,@"Linux AIR/MTLB compute",report);
    [(id)function release];[(id)lib release];
  }
  [report appendFormat:@"[%@] Original MSL and Linux-AIR both match expected values\n",referenceOK&&offlineOK?@"PASS":@"FAIL"];
  return referenceOK&&offlineOK;
}
#include "V3Fixtures.inc"
#include "V3GradientFramebuffer.inc"

@protocol UIApplicationDelegate
@end
@protocol UIWindowSceneDelegate
@end
@interface LabAppDelegate : UIResponder <UIApplicationDelegate>
@end
@implementation LabAppDelegate
@end
@interface LabSceneDelegate : UIResponder <UIWindowSceneDelegate> {
  UIWindow *_window;
  UITextView *_text;
}
- (void)runShaders:(id)unused;
@end
@implementation LabSceneDelegate
- (UIWindow *)window { return _window; }
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options {
  (void)session; (void)options;
  _window=[[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
  UIViewController *controller=[[UIViewController alloc] init];
  [_window setRootViewController:controller];
  UIView *view=[controller view];
  [view setBackgroundColor:[UIColor systemBackgroundColor]];
  _text=[[UITextView alloc] initWithFrame:[view bounds]];
  [_text setAutoresizingMask:(1U<<1)|(1U<<4)];
  [_text setBackgroundColor:[UIColor systemBackgroundColor]];
  [_text setTextColor:[UIColor labelColor]];
  [_text setFont:[UIFont monospacedSystemFontOfSize:13 weight:0]];
  [_text setEditable:0]; [_text setSelectable:1];
  [_text setText:@"Impeller Linux AIR/MTLB verifier\nStarting worker; keep the app in the foreground until completion."];
  [view addSubview:_text];
  [_window makeKeyAndVisible];
  [NSThread detachNewThreadSelector:@selector(runShaders:) toTarget:self withObject:nil];
}

- (void)runShaders:(id)unused {
  (void)unused;
  @autoreleasepool {
    NSMutableString *report=[NSMutableString string];
    [report appendFormat:@"Impeller Linux AIR/MTLB full-group and specialization runtime verification v3\nLinux-built ARM64 native app\nDevice %@, iOS %@\nEngine source 95122026668d\nModern iOS18 + source-derived original legacy profile. Not full Engine.\n\n",
      [[UIDevice currentDevice] model],[[UIDevice currentDevice] systemVersion]];
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    if(!device) { [report appendFormat:@"[FAIL] Real Metal device unavailable.\nCOMPUTE NOT RUN; ARM 1/2/3 NOT RUN.\nCOMPLETE: precondition failed.\n"];SaveAndPresent(_text,report);return; }
    [report appendFormat:@"[PASS] MTLDevice %@\n",[device name]];
    ComputeControl(device,report);
    NSString *m=[[NSBundle mainBundle] pathForResource:@"AIRManifest" ofType:@"plist"];
    NSArray *manifest=m?[NSArray arrayWithContentsOfFile:m]:nil;
    if([manifest count]!=6) {
      [report appendFormat:@"[FAIL] Expected 6 exact artifact rows, got %lu\nCOMPUTE exact rows NOT RUN; ARM 1/2/3 NOT RUN.\nCOMPLETE: precondition failed.\n",[manifest count]];
      SaveAndPresent(_text,report);return;
    }
    NSString *root=[[NSBundle mainBundle] bundlePath];
    NSUInteger passed=0,computeCount=0;
    for(NSUInteger i=0;i<[manifest count];i++) {
      @autoreleasepool {
        NSDictionary *row=[manifest objectAtIndex:i];
        NSUInteger stage=[(NSNumber *)[row objectForKey:@"stage"] unsignedLongValue];
        if(stage==3) {computeCount++; if(TestComputeRow(device,root,row,report)) passed++;}
        Present(_text,report);
      }
    }
    [report appendFormat:@"\n[%@] Exact original compute cases with Linux AIR verified against reference: %lu/%lu.\n",passed==2&&computeCount==2?@"PASS":@"FAIL",passed,computeCount];
    Present(_text,report);
    BOOL reference=RenderGate(device,root,manifest,0,report,_text);Present(_text,report);
    BOOL offline=RenderGate(device,root,manifest,1,report,_text);Present(_text,report);
    NSString *lm=[[NSBundle mainBundle] pathForResource:@"LegacyManifest" ofType:@"plist"];
    NSArray *legacyManifest=lm?[NSArray arrayWithContentsOfFile:lm]:nil;
    BOOL legacy=0,diagnostic=0,diagnosticRan=0;
    if([legacyManifest count]==10){
      [report appendFormat:@"\nStarting third independent render arm (legacy combined 10-entry).\n"];Present(_text,report);
      legacy=RenderGate(device,root,legacyManifest,2,report,_text);Present(_text,report);
      if(!legacy){
        [report appendFormat:@"\nCombined arm failed. Separate same-byte individual legacy diagnostic; never a combined PASS.\n"];Present(_text,report);
        diagnosticRan=1;diagnostic=RenderGate(device,root,legacyManifest,3,report,_text);Present(_text,report);
      }
    }else [report appendFormat:@"[FAIL] Expected 10 exact legacy artifact rows, got %lu; legacy render not run.\n",[legacyManifest count]];
    // Independent new group loads, no fallback to earlier partial library.
    BOOL entityInventory=0,modernInventory=0,framebufferInventory=0;
    id<MTLLibrary> entity=AuditFullGroup(device,root,@"Entity",@"EntityGroupManifest",57,&entityInventory,report,_text);Present(_text,report);
    id<MTLLibrary> modern=AuditFullGroup(device,root,@"Modern SSBO",@"ModernGroupManifest",5,&modernInventory,report,_text);Present(_text,report);
    id<MTLLibrary> framebuffer=AuditFullGroup(device,root,@"Framebuffer",@"FramebufferGroupManifest",2,&framebufferInventory,report,_text);Present(_text,report);
    BOOL glyph=GlyphGate(device,entity,report);Present(_text,report);
    BOOL gradient=ModernGate(device,entity,modern,report);Present(_text,report);
    BOOL fb=FramebufferGate(device,framebuffer,report);Present(_text,report);
    AuditAccessibility(report);Present(_text,report);
    [report appendFormat:@"\nV3 independent group metadata verdicts: Entity %@; Modern %@; Framebuffer %@; Glyph specialization %@; Modern linear runtime SSBO %@; Framebuffer actual input color %@. AX probe above is independent data, not aggregate PASS.\n",entityInventory?@"PASS":@"FAIL",modernInventory?@"PASS":@"FAIL",framebufferInventory?@"PASS":@"FAIL",entity?(glyph?@"PASS":@"FAIL"):@"NOT RUN",(entity&&modern)?(gradient?@"PASS":@"FAIL"):@"NOT RUN",framebuffer?(fb?@"PASS":@"FAIL"):@"NOT RUN"];
    [(id)entity release];[(id)modern release];[(id)framebuffer release];
    [report appendFormat:@"\n=== Independent verdicts ===\nCOMPUTE original references and modern offline: %@ (%lu/%lu).\nARM 1 Original MSL render: %@\nARM 2 Linux iOS18 offline render: %@\nARM 3 Linux legacy combined render: %@\nLegacy individual separate diagnostic: %@\nCOMPLETE. Completion is not an aggregate PASS. Standalone Metal subset only; no actual Flutter Engine, first-frame execution, complete all-shader execution or iOS15 device-runtime claim.\n",
      passed==2&&computeCount==2?@"PASS":@"FAIL",passed,computeCount,reference?@"PASS":@"FAIL",offline?@"PASS":@"FAIL",legacy?@"PASS":([legacyManifest count]==10?@"FAIL":@"NOT RUN"),diagnosticRan?(diagnostic?@"PASS":@"FAIL"):@"NOT RUN"];
    SaveAndPresent(_text,report);
  }
}
@end
int main(int argc,char **argv) {
  @autoreleasepool {
    return UIApplicationMain(argc,argv,nil,NSStringFromClass([LabAppDelegate class]));
  }
}
