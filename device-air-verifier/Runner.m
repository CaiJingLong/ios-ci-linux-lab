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
@protocol MTLComputeCommandEncoder
- (void)setComputePipelineState:(id<MTLComputePipelineState>)pipeline;
- (void)setBuffer:(id<MTLBuffer>)buffer offset:(NSUInteger)offset atIndex:(NSUInteger)index;
- (void)dispatchThreads:(MTLSize)grid threadsPerThreadgroup:(MTLSize)groups;
- (void)dispatchThreadgroups:(MTLSize)groups threadsPerThreadgroup:(MTLSize)threads;
- (void)endEncoding;
@end
@protocol MTLCommandBuffer
- (id<MTLComputeCommandEncoder>)computeCommandEncoder;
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
@end
@protocol MTLDevice
- (NSString *)name;
- (id<MTLLibrary>)newLibraryWithSource:(NSString *)source options:(id)options error:(NSError **)error;
- (id<MTLLibrary>)newLibraryWithData:(dispatch_data_t)data error:(NSError **)error;
- (id<MTLComputePipelineState>)newComputePipelineStateWithFunction:(id<MTLFunction>)function error:(NSError **)error;
- (id<MTLRenderPipelineState>)newRenderPipelineStateWithDescriptor:(MTLRenderPipelineDescriptor *)descriptor error:(NSError **)error;
- (id<MTLCommandQueue>)newCommandQueue;
- (id<MTLBuffer>)newBufferWithLength:(NSUInteger)length options:(NSUInteger)options;
@end
extern id<MTLDevice> MTLCreateSystemDefaultDevice(void);

static NSString *ErrorText(NSError *error) {
  NSString *message = [error localizedDescription];
  return message ? message : @"No NSError returned";
}
static double Milliseconds(uint64_t start, uint64_t end, mach_timebase_info_data_t scale) {
  return scale.denom ? ((double)(end-start) * scale.numer / scale.denom / 1e6) : -1;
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

static void RenderPipelineProbe(id<MTLDevice> device,id<MTLFunction> vertex,id<MTLFunction> fragment,
                                NSMutableString *report,mach_timebase_info_data_t scale) {
  if (!vertex || !fragment) {
    [report appendFormat:@"[SKIP] Actual upstream solid_fill render pipeline: one or both expected entrypoints unavailable.\n"];
    return;
  }
  // The source pair has exactly one vertex input: position (vec2, location
  // 0), verified at package time from its reflection JSON/MSL. Bind that
  // attribute to vertex buffer 30, free of actual shader uniform bindings.
  // Only create pipeline state; no draw and no pixel-equivalence claims.
  MTLVertexDescriptor *layout=[MTLVertexDescriptor vertexDescriptor];
  MTLVertexAttributeDescriptor *attribute=[[layout attributes] objectAtIndexedSubscript:0];
  [attribute setFormat:29]; // MTLVertexFormatFloat2
  [attribute setOffset:0]; [attribute setBufferIndex:30];
  MTLVertexBufferLayoutDescriptor *buffer=[[layout layouts] objectAtIndexedSubscript:30];
  [buffer setStride:8]; [buffer setStepFunction:1]; [buffer setStepRate:1];
  MTLRenderPipelineDescriptor *descriptor=[[MTLRenderPipelineDescriptor alloc] init];
  [descriptor setVertexFunction:vertex];
  [descriptor setFragmentFunction:fragment];
  [descriptor setVertexDescriptor:layout];
  [[[descriptor colorAttachments] objectAtIndexedSubscript:0] setPixelFormat:70]; // RGBA8Unorm
  NSError *error=nil;
  uint64_t start=mach_absolute_time();
  id<MTLRenderPipelineState> pipe=[device newRenderPipelineStateWithDescriptor:descriptor error:&error];
  double ms=Milliseconds(start,mach_absolute_time(),scale);
  [report appendFormat:@"[%@] Actual solid_fill vertex+fragment render pipeline creation, %.2f ms: %@\n",
      pipe?@"PASS":@"FAIL",ms,error?ErrorText(error):@"No error"];
  [report appendFormat:@"Render/pixel execution is NOT tested. This validates state creation only.\n"];
  [descriptor release];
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
    [report appendFormat:@"Impeller Linux AIR/MTLB runtime verification\nLinux-built ARM64 native app\nDevice %@, iOS %@\nEngine source 95122026668d\nOffline translator targets iOS18; never a full Engine replacement.\n\n",
      [[UIDevice currentDevice] model],[[UIDevice currentDevice] systemVersion]];
    mach_timebase_info_data_t scale={0,0};
    (void)mach_timebase_info(&scale);
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    if(!device) { [report appendFormat:@"[FAIL] Real Metal device unavailable.\n"];SaveAndPresent(_text,report);return; }
    [report appendFormat:@"[PASS] MTLDevice %@\n",[device name]];
    ComputeControl(device,report);
    NSString *m=[[NSBundle mainBundle] pathForResource:@"AIRManifest" ofType:@"plist"];
    NSArray *manifest=m?[NSArray arrayWithContentsOfFile:m]:nil;
    if([manifest count]<2 || [manifest count]>3) {
      [report appendFormat:@"[FAIL] Expected 2 or 3 exact artifact rows, got %lu\n",[manifest count]];
      SaveAndPresent(_text,report);return;
    }
    NSString *root=[[NSBundle mainBundle] bundlePath];
    NSUInteger passed=0,computeCount=0;
    for(NSUInteger i=0;i<[manifest count];i++) {
      @autoreleasepool {
        NSDictionary *row=[manifest objectAtIndex:i];
        NSUInteger stage=[(NSNumber *)[row objectForKey:@"stage"] unsignedLongValue];
        if(stage==3) {computeCount++; if(TestComputeRow(device,root,row,report)) passed++;}
        else if(stage==2) {
          NSString *entry=[row objectForKey:@"entrypoint"];
          [report appendFormat:@"\nOptional coordinate-independent solid_fill fragment: library load and render pipeline creation only.\n"];
          id<MTLLibrary> frag=LoadOffline(device,[root stringByAppendingPathComponent:[row objectForKey:@"metallib"]],entry,2,report);
          NSError *err=nil;
          NSString *v=[NSString stringWithContentsOfFile:[root stringByAppendingPathComponent:@"Shaders/solid_fill.vert.metal"] encoding:4 error:&err];
          id<MTLLibrary> vert=v?[device newLibraryWithSource:v options:nil error:&err]:nil;
          id<MTLFunction> vf=vert?[vert newFunctionWithName:@"imp_solid_fill_vertex_main"]:nil;
          id<MTLFunction> ff=frag?[frag newFunctionWithName:entry]:nil;
          RenderPipelineProbe(device,vf,ff,report,scale);
          [(id)vf release];[(id)ff release];[(id)vert release];[(id)frag release];
        }
        Present(_text,report);
      }
    }
    [report appendFormat:@"\n[%@] Exact original compute cases with Linux AIR verified against reference: %lu/%lu.\nCOMPLETE. Actual device results only; no full engine or original iOS15 profile claim.\n",passed==2&&computeCount==2?@"PASS":@"FAIL",passed,computeCount];
    SaveAndPresent(_text,report);
  }
}
@end
int main(int argc,char **argv) {
  @autoreleasepool {
    return UIApplicationMain(argc,argv,nil,NSStringFromClass([LabAppDelegate class]));
  }
}
