// Bare public iOS ABI declarations. Actual implementations come from the device.
// This standalone verifier intentionally does not link the prebuilt Flutter engine.
typedef _Bool BOOL;
typedef unsigned long NSUInteger;
typedef long NSInteger;
typedef double CGFloat;
typedef struct { CGFloat x,y; } CGPoint;
typedef struct { CGFloat width,height; } CGSize;
typedef struct { CGPoint origin; CGSize size; } CGRect;
typedef struct { NSUInteger location,length; } NSRange;
typedef struct { NSUInteger width,height,depth; } MTLSize;
#define nil ((id)0)
#define NSNotFound ((NSInteger)0x7fffffffffffffffL)

__attribute__((objc_root_class)) @interface NSObject
+ (instancetype)alloc;
+ (instancetype)new;
+ (Class)class;
- (instancetype)init;
- (void)release;
@end
@class NSString, NSError, NSArray, NSURL, NSBundle;
@interface NSString : NSObject
+ (instancetype)stringWithUTF8String:(const char *)value;
+ (instancetype)stringWithContentsOfFile:(NSString *)path encoding:(NSUInteger)encoding error:(NSError **)error;
- (const char *)UTF8String;
- (NSRange)rangeOfString:(NSString *)value;
@end
@interface NSMutableString : NSString
+ (instancetype)string;
- (void)appendFormat:(NSString *)format, ...;
@end
@interface NSArray : NSObject
- (NSUInteger)count;
- (id)objectAtIndex:(NSUInteger)index;
- (BOOL)containsObject:(id)object;
@end
@interface NSError : NSObject
- (NSString *)localizedDescription;
@end
@interface NSBundle : NSObject
+ (instancetype)mainBundle;
- (NSString *)privateFrameworksPath;
- (NSString *)pathForResource:(NSString *)name ofType:(NSString *)extension;
@end
@interface NSURL : NSObject
+ (instancetype)fileURLWithPath:(NSString *)path;
@end
@interface NSLocale : NSObject
+ (instancetype)currentLocale;
@end
@interface NSDateFormatter : NSObject
+ (NSString *)dateFormatFromTemplate:(NSString *)format options:(NSUInteger)options locale:(NSLocale *)locale;
@end
@interface NSString (Path)
- (NSString *)stringByAppendingPathComponent:(NSString *)name;
@end
extern Class NSClassFromString(NSString *);
extern NSString *NSStringFromClass(Class);
extern void *dlopen(const char *, int);
extern char *dlerror(void);
@interface NSObject (HourFormatPublicABI)
+ (BOOL)isAlwaysUse24HourFormat;
@end

@class UIWindowScene, UIScene, UISceneSession, UISceneConnectionOptions, UIApplication, UIView;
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
@protocol MTLDevice
- (NSString *)name;
- (id<MTLLibrary>)newLibraryWithSource:(NSString *)source options:(id)options error:(NSError **)error;
- (id<MTLLibrary>)newLibraryWithURL:(NSURL *)url error:(NSError **)error;
- (id<MTLComputePipelineState>)newComputePipelineStateWithFunction:(id<MTLFunction>)function error:(NSError **)error;
- (id<MTLCommandQueue>)newCommandQueue;
- (id<MTLBuffer>)newBufferWithLength:(NSUInteger)length options:(NSUInteger)options;
@end
extern id<MTLDevice> MTLCreateSystemDefaultDevice(void);

static NSString *ErrorText(NSError *error) {
  NSString *message = [error localizedDescription];
  return message ? message : @"No NSError returned";
}

static void HourFormatTest(NSMutableString *report) {
  Class existing = NSClassFromString(@"FlutterHourFormat");
  if (existing) {
    [report appendFormat:@"[FAIL] HourFormat: class was already loaded before our probe.\n"];
    return;
  }
  NSString *framework = [[[NSBundle mainBundle] privateFrameworksPath]
      stringByAppendingPathComponent:@"FlutterHourFormatProbe.framework/FlutterHourFormatProbe"];
  // RTLD_NOW | RTLD_LOCAL; ordinary dlopen of app's own signed embedded framework.
  void *handle = dlopen([framework UTF8String], 2 | 4);
  if (!handle) {
    const char *message = dlerror();
    [report appendFormat:@"[FAIL] HourFormat dylib load: %@\n",
        message ? [NSString stringWithUTF8String:message] : @"No dlerror"];
    return;
  }
  [report appendFormat:@"[PASS] Source-built HourFormat dylib loaded.\n"];
  Class cls = NSClassFromString(@"FlutterHourFormat");
  if (!cls) {
    [report appendFormat:@"[FAIL] FlutterHourFormat class missing.\n"];
    return;
  }
  // Real upstream class method and real current-locale Foundation API.
  // No stub bodies, no prebuilt engine in application.
  BOOL observed = [cls isAlwaysUse24HourFormat];
  NSString *format = [NSDateFormatter dateFormatFromTemplate:@"j" options:0 locale:[NSLocale currentLocale]];
  if (!format) {
    [report appendFormat:@"[FAIL] Foundation returned no current-locale date format.\n"];
    return;
  }
  BOOL expected = [format rangeOfString:@"a"].location == (NSUInteger)NSNotFound;
  [report appendFormat:@"[%@] HourFormat method: actual=%d expected=%d, locale format=%@\n\n",
        observed == expected ? @"PASS" : @"FAIL", (int)observed, (int)expected, format];
  // Keep the loaded ObjC class's image resident.
}

static void MetalTests(NSMutableString *report) {
  id<MTLDevice> device = MTLCreateSystemDefaultDevice();
  if (!device) {
    [report appendFormat:@"[FAIL] MTLCreateSystemDefaultDevice returned nil.\n[SKIP] All Metal tests.\n"];
    return;
  }
  [report appendFormat:@"[PASS] Real MTLDevice: %@\n", [device name]];
  // An independent, tiny MSL positive control. In addition to compile/link,
  // dispatch one real GPU work item and check shared-buffer contents.
  NSError *error = nil;
  NSString *control =
      @"#include <metal_stdlib>\nusing namespace metal;\n"
       "kernel void lab_control(device uint *out [[buffer(0)]], uint id [[thread_position_in_grid]]) { out[id] = 0x1234abcd; }\n";
  id<MTLLibrary> positive = [device newLibraryWithSource:control options:nil error:&error];
  if (!positive) {
    [report appendFormat:@"[FAIL] MSL GPU control compile: %@\n", ErrorText(error)];
  } else {
    id<MTLFunction> f = [positive newFunctionWithName:@"lab_control"];
    error = nil;
    id<MTLComputePipelineState> pipeline = f ? [device newComputePipelineStateWithFunction:f error:&error] : nil;
    id<MTLBuffer> buffer = [device newBufferWithLength:sizeof(unsigned int) options:0];
    id<MTLCommandQueue> queue = [device newCommandQueue];
    unsigned int *value = buffer ? [buffer contents] : 0;
    if (!pipeline || !value || !queue) {
      [report appendFormat:@"[FAIL] MSL GPU control setup: %@\n", ErrorText(error)];
    } else {
      *value = 0;
      id<MTLCommandBuffer> cmd = [queue commandBuffer];
      id<MTLComputeCommandEncoder> encoder = [cmd computeCommandEncoder];
      if (!encoder) {
        [report appendFormat:@"[FAIL] MSL GPU control encoder unavailable.\n"];
      } else {
        [encoder setComputePipelineState:pipeline];
        [encoder setBuffer:buffer offset:0 atIndex:0];
        MTLSize one = {1,1,1};
        [encoder dispatchThreads:one threadsPerThreadgroup:one];
        [encoder endEncoding];
        [cmd commit];
        [cmd waitUntilCompleted];
        BOOL ok = [cmd status] == 4 && *value == 0x1234abcdU;
        [report appendFormat:@"[%@] MSL positive control GPU execution: status=%lu data=0x%08x error=%@\n",
          ok ? @"PASS" : @"FAIL", [cmd status], *value, ErrorText([cmd error])];
      }
    }
  }
  NSBundle *bundle = [NSBundle mainBundle];
  NSString *sourcePath = [bundle pathForResource:@"EngineShader" ofType:@"metal"];
  NSString *candidatePath = [bundle pathForResource:@"EngineCandidate" ofType:@"metallib"];
  error = nil;
  NSString *source = sourcePath ? [NSString stringWithContentsOfFile:sourcePath encoding:4 error:&error] : nil;
  if (!source) {
    [report appendFormat:@"[FAIL] Source-derived shader resource: %@\n", ErrorText(error)];
  }
  error = nil;
  id<MTLLibrary> sourceLib = source ? [device newLibraryWithSource:source options:nil error:&error] : nil;
  NSArray *sourceNames = [sourceLib functionNames];
  if (sourceLib && [sourceNames count]) {
    [report appendFormat:@"[PASS] Exact source-derived MSL compiled by Apple Metal. Functions: %@\n",sourceNames];
  } else {
    [report appendFormat:@"[FAIL] Exact source-derived MSL runtime compile: %@\n", ErrorText(error)];
  }
  error = nil;
  id<MTLLibrary> candidate = candidatePath ? [device newLibraryWithURL:[NSURL fileURLWithPath:candidatePath] error:&error] : nil;
  NSArray *candidateNames = [candidate functionNames];
  if (!candidate || ![candidateNames count]) {
    [report appendFormat:@"[FAIL] Scion candidate metallib load: %@\n", ErrorText(error)];
    [report appendFormat:@"[SKIP] Scion candidate Metal function comparison.\n"];
    return;
  }
  [report appendFormat:@"[PASS] Scion candidate accepted by real Metal; functions: %@\n",candidateNames];
  if (!sourceLib || ![sourceNames count]) {
    [report appendFormat:@"[SKIP] Runtime-source vs Scion names comparison (source unavailable).\n"];
    return;
  }
  BOOL compatible = [candidateNames count] == [sourceNames count];
  for (NSUInteger i = 0; i < [sourceNames count]; ++i) {
    NSString *name = [sourceNames objectAtIndex:i];
    id<MTLFunction> cf = [candidate newFunctionWithName:name];
    id<MTLFunction> sf = [sourceLib newFunctionWithName:name];
    if (![candidateNames containsObject:name] || !cf || !sf) compatible = 0;
  }
  [report appendFormat:@"[%@] Same function names and actual newFunctionWithName: results.\n",
     compatible ? @"PASS" : @"FAIL"];
  [report appendFormat:@"Candidate shader rendering is NOT tested; load/function creation is the claimed scope.\n"];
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
}
@end
@implementation LabSceneDelegate
- (UIWindow *)window { return _window; }
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options {
  (void)session; (void)options;
  _window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
  UIViewController *controller = [[UIViewController alloc] init];
  [_window setRootViewController:controller];
  UIView *view = [controller view];
  [view setBackgroundColor:[UIColor systemBackgroundColor]];
  UITextView *text = [[UITextView alloc] initWithFrame:[view bounds]];
  [text setAutoresizingMask:(1U << 1) | (1U << 4)];
  [text setBackgroundColor:[UIColor systemBackgroundColor]];
  [text setTextColor:[UIColor labelColor]];
  [text setFont:[UIFont monospacedSystemFontOfSize:15 weight:0]];
  [text setEditable:0];
  [text setSelectable:1];
  [view addSubview:text];
  [_window makeKeyAndVisible];
  NSMutableString *report = [NSMutableString string];
  [report appendFormat:@"Source Engine Verification\nLinux-built iPhoneOS ARM64\nDevice: %@, iOS %@\nEngine source: 95122026668d\n\n", [[UIDevice currentDevice] model], [[UIDevice currentDevice] systemVersion]];
  HourFormatTest(report);
  MetalTests(report);
  [report appendFormat:@"\nBuild artifacts came from Linux. Only the above device results count. No full Flutter Engine runtime tested.\n"];
  [text setText:report];
}
@end
int main(int argc, char **argv) {
  @autoreleasepool {
    return UIApplicationMain(argc, argv, nil, NSStringFromClass([LabAppDelegate class]));
  }
}
