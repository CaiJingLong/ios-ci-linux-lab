#import <Flutter/Flutter.h>
#import <UIKit/UIKit.h>
@interface OldLabSceneDelegate : FlutterSceneDelegate
@end
@implementation OldLabSceneDelegate
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options {
  UIWindow *window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
  FlutterViewController *controller = [[FlutterViewController alloc] initWithProject:nil nibName:nil bundle:nil];
  window.rootViewController = controller;
  [controller release];
  self.window = window;
  [window makeKeyAndVisible];
  [window release];
  [super scene:scene willConnectToSession:session options:options];
}
@end
int main(int argc, char **argv) {
  @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass([FlutterAppDelegate class])); }
}
