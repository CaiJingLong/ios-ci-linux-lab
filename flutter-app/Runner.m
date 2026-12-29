#import <Flutter/Flutter.h>
#import <UIKit/UIKit.h>

@interface LabAppDelegate : FlutterAppDelegate
@end

@implementation LabAppDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    FlutterViewController *controller = [[FlutterViewController alloc] initWithProject:nil nibName:nil bundle:nil];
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
