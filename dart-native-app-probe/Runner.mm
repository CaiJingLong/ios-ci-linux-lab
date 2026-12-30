// Public iPhoneOS ABI declarations only; real UIKit/Foundation at device link.
// The two objects in this probe are compiled on Linux. The actual Dart VM
// closure comes from the verified upstream source target.
typedef bool BOOL;
typedef unsigned long NSUInteger;
typedef double CGFloat;
typedef struct { CGFloat x,y; } CGPoint;
typedef struct { CGFloat width,height; } CGSize;
typedef struct { CGPoint origin; CGSize size; } CGRect;
#define nil ((id)0)
__attribute__((objc_root_class)) @interface NSObject
+ (instancetype)alloc;
+ (Class)class;
- (instancetype)init;
@end
@interface NSString : NSObject
+ (instancetype)stringWithFormat:(NSString *)format, ...;
- (const char *)UTF8String;
- (NSString *)stringByAppendingPathComponent:(NSString *)name;
@end
@interface NSBundle : NSObject
+ (instancetype)mainBundle;
- (NSString *)privateFrameworksPath;
@end
extern "C" NSString *NSStringFromClass(Class);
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
extern "C" int UIApplicationMain(int, char **, NSString *, NSString *);
extern int lab_dart_consumer_main(int, char **);
@protocol UIApplicationDelegate
@end
@protocol UIWindowSceneDelegate
@end
@interface NativeDartAppDelegate : UIResponder <UIApplicationDelegate>
@end
@implementation NativeDartAppDelegate
@end
@interface NativeDartSceneDelegate : UIResponder <UIWindowSceneDelegate> {
  UIWindow *_window;
}
@end
@implementation NativeDartSceneDelegate
- (UIWindow *)window { return _window; }
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options {
  (void)session; (void)options;
  _window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
  UIViewController *controller = [[UIViewController alloc] init];
  [_window setRootViewController:controller];
  UIView *view = [controller view];
  [view setBackgroundColor:[UIColor systemBackgroundColor]];
  UITextView *text = [[UITextView alloc] initWithFrame:[view bounds]];
  [text setAutoresizingMask:(1U<<1)|(1U<<4)];
  [text setBackgroundColor:[UIColor systemBackgroundColor]];
  [text setTextColor:[UIColor labelColor]];
  [text setFont:[UIFont monospacedSystemFontOfSize:15 weight:0]];
  [text setEditable:0]; [text setSelectable:1];
  [text setText:@"Running the actual source VM..."];
  [view addSubview:text]; [_window makeKeyAndVisible];
  NSString *snapshot = [[[NSBundle mainBundle] privateFrameworksPath]
      stringByAppendingPathComponent:@"PureDartSnapshot.framework/PureDartSnapshot"];
  const char *path = [snapshot UTF8String];
  char program[] = "NativeDartProbe";
  char *argv[] = {program, const_cast<char *>(path), nullptr};
  // This returns zero only after successful real Dart initialization,
  // isolate creation, Dart_Invoke(probeResult), value 42 and VM cleanup.
  int rc = path ? lab_dart_consumer_main(2, argv) : 4;
  [text setText:[NSString stringWithFormat:
    @"Dart native source VM verification\n\n%@\nResult status: %d\nExpected Dart value: 42\n\nLinux-built native objects; Mac SDK final link only. No Flutter.framework.",
    rc == 0 ? @"PASS: source VM returned 42 and cleaned up" : @"FAIL: see device console for exact Dart API error", rc]];
}
@end
int main(int argc,char **argv) {
  @autoreleasepool {
    return UIApplicationMain(argc,argv,nil,NSStringFromClass([NativeDartAppDelegate class]));
  }
}
