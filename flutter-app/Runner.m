#import <Flutter/Flutter.h>
#import <UIKit/UIKit.h>

// The integrated experiment links the independently compiled plugin object.
#ifdef LAB_WITH_PLUGIN
extern void RegisterLabPlugin(NSObject<FlutterPluginRegistry> *registry);
#endif

@interface LabAppDelegate : FlutterAppDelegate
@end

@implementation LabAppDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    FlutterViewController *controller = [[FlutterViewController alloc] initWithProject:nil nibName:nil bundle:nil];
#ifdef LAB_WITH_PLUGIN
    RegisterLabPlugin(controller);
#endif
    UIWindow *window = [[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    window.rootViewController = controller;
    self.window = window;
    [window makeKeyAndVisible];
    return [super application:application didFinishLaunchingWithOptions:launchOptions];
}
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass([LabAppDelegate class]));
    }
}
