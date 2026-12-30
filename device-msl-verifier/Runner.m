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
  NSString *path=[NSHomeDirectory() stringByAppendingPathComponent:@"Documents/msl-report.txt"];
  [immutable writeToFile:path atomically:1 encoding:4 error:0];
  // UIKit changes only occur on the main thread. The worker waits for
  // delivery before releasing this independent immutable report snapshot.
  [view performSelectorOnMainThread:@selector(setText:) withObject:immutable waitUntilDone:1];
  [immutable release];
}
static void SaveAndPresent(UITextView *view, NSMutableString *report) {
  NSString *path = [NSHomeDirectory() stringByAppendingPathComponent:@"Documents/msl-report.txt"];
  NSError *error = nil;
  BOOL saved = [report writeToFile:path atomically:1 encoding:4 error:&error];
  [report appendFormat:@"[%@] Local report (Documents/msl-report.txt): %@\n",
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
  [_text setText:@"Impeller exact iOS MSL verifier\nStarting worker; keep the app in the foreground until completion."];
  [view addSubview:_text];
  [_window makeKeyAndVisible];
  [NSThread detachNewThreadSelector:@selector(runShaders:) toTarget:self withObject:nil];
}

- (void)runShaders:(id)unused {
  (void)unused;
  @autoreleasepool {
    NSMutableString *report=[NSMutableString string];
    [report appendFormat:@"Impeller exact iOS MSL runtime verification\nLinux-built ARM64 native app\nDevice: %@, iOS %@\nEngine source: 95122026668d\nOptions: nil (same as upstream runtime RegisterFunction)\n\n",
      [[UIDevice currentDevice] model],[[UIDevice currentDevice] systemVersion]];
    mach_timebase_info_data_t scale={0,0};
    if (mach_timebase_info(&scale)!=0 || !scale.denom)
      [report appendFormat:@"[WARN] Monotonic timing unavailable (-1 ms).\n"];
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    if (!device) {
      [report appendFormat:@"[FAIL] Real MTLDevice unavailable; all shader tests skipped.\n"]; SaveAndPresent(_text,report); return;
    }
    [report appendFormat:@"[PASS] MTLDevice: %@\n",[device name]];
    ComputeControl(device,report);
    NSString *manifestPath=[[NSBundle mainBundle] pathForResource:@"MSLManifest" ofType:@"plist"];
    NSArray *manifest=manifestPath?[NSArray arrayWithContentsOfFile:manifestPath]:nil;
    if ([manifest count]!=64) {
      [report appendFormat:@"[FAIL] Expected 64 exact MSL manifest rows; got %lu.\n",[manifest count]];
      SaveAndPresent(_text,report); return;
    }
    NSString *root=[[NSBundle mainBundle] bundlePath];
    [report appendFormat:@"\n64 source compilation + expected export/stage tests:\n"];
    Present(_text,report);
    NSUInteger compiled=0,passed=0;
    double compilerMs=0;
    uint64_t totalStart=mach_absolute_time();
    id<MTLFunction> solidVertex=nil,solidFragment=nil;
    id<MTLLibrary> solidVertexLib=nil,solidFragmentLib=nil;
    for (NSUInteger i=0;i<[manifest count];i++) {
      @autoreleasepool {
        NSDictionary *row=[manifest objectAtIndex:i];
        NSString *rel=[row objectForKey:@"path"];
        NSString *entry=[row objectForKey:@"entrypoint"];
        NSUInteger stage=[(NSNumber *)[row objectForKey:@"stage"] unsignedLongValue];
        NSString *path=[root stringByAppendingPathComponent:rel];
        NSError *error=nil;
        NSString *msl=[NSString stringWithContentsOfFile:path encoding:4 error:&error];
        if (!msl) {
          [report appendFormat:@"[%02lu/64 FAIL] %@ resource read: %@\n",i+1,rel,ErrorText(error)];
          Present(_text,report); continue;
        }
        error=nil;
        uint64_t start=mach_absolute_time();
        // Exact generated MSL bytes, no rewrites, no Scion, no metallib.
        id<MTLLibrary> lib=[device newLibraryWithSource:msl options:nil error:&error];
        double ms=Milliseconds(start,mach_absolute_time(),scale);
        if (ms>=0) compilerMs+=ms;
        if (!lib) {
          [report appendFormat:@"[%02lu/64 FAIL] %@ %.2f ms compile: %@\n",i+1,rel,ms,ErrorText(error)];
          Present(_text,report); continue;
        }
        compiled++;
        NSArray *names=[lib functionNames];
        id<MTLFunction> function=[lib newFunctionWithName:entry];
        BOOL ok=[names containsObject:entry] && function && [function functionType]==stage;
        if (ok) passed++;
        [report appendFormat:@"[%02lu/64 %@] %@ %.2f ms; entry=%@ expectedStage=%lu actualStage=%lu exports=%@%@%@\n",
          i+1,ok?@"PASS":@"FAIL",rel,ms,entry,stage,function?[function functionType]:0,names,
          error?@" warning=":@"",error?ErrorText(error):@""];
        if (ok && [rel isEqualToString:@"Shaders/entity_shaders/shaders/solid_fill.vert.metal"]) {
          solidVertex=function; solidVertexLib=lib;
        } else if (ok && [rel isEqualToString:@"Shaders/entity_shaders/shaders/solid_fill.frag.metal"]) {
          solidFragment=function; solidFragmentLib=lib;
        } else {
          [(id)function release]; [(id)lib release];
        }
        Present(_text,report);
      }
    }
    double elapsed=Milliseconds(totalStart,mach_absolute_time(),scale);
    [report appendFormat:@"\n[%@] Shader result: compiled %lu/64, exact export+stage %lu/64.\nCompiler call total %.2f ms; overall shader-loop %.2f ms (includes resource reads, report save and UI updates).\n",
      passed==64?@"PASS":@"FAIL",compiled,passed,scale.denom?compilerMs:-1,elapsed];
    RenderPipelineProbe(device,solidVertex,solidFragment,report,scale);
    [(id)solidVertex release]; [(id)solidFragment release]; [(id)solidVertexLib release]; [(id)solidFragmentLib release];
    [report appendFormat:@"\nCOMPLETE. Device results only; no full engine/rendering equivalence claim.\n"];
    SaveAndPresent(_text,report);
  }
}
@end
int main(int argc,char **argv) {
  @autoreleasepool {
    return UIApplicationMain(argc,argv,nil,NSStringFromClass([LabAppDelegate class]));
  }
}
