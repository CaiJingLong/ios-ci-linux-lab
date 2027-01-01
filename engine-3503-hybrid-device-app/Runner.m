// New original app host using actual Flutter public framework headers.
// Flutter Dart UI and assets are exact prior independent Linux AOT source results.
#import <Flutter/Flutter.h>
#import <UIKit/UIKit.h>

@interface LabSceneDelegate : FlutterSceneDelegate
@end

@implementation LabSceneDelegate
- (void)scene:(UIScene *)scene
    willConnectToSession:(UISceneSession *)session
                 options:(UISceneConnectionOptions *)connectionOptions {
  UIWindow *window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
  FlutterViewController *controller =
      [[FlutterViewController alloc] initWithProject:nil nibName:nil bundle:nil];
  window.rootViewController = controller;
  [controller release];
  self.window = window;
  [window makeKeyAndVisible];
  [window release];
  [super scene:scene willConnectToSession:session options:connectionOptions];
}
@end

int main(int argc, char **argv) {
  @autoreleasepool {
    return UIApplicationMain(argc, argv, nil, NSStringFromClass([FlutterAppDelegate class]));
  }
}
