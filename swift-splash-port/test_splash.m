#import "FlutterSplashScreenManager.h"
#include <stdlib.h>
#include <stdio.h>
static void check(BOOL ok, const char *name) {
  if (!ok) { fprintf(stderr, "FAIL: %s\n", name); exit(1); }
  printf("PASS: %s\n", name);
}
static void waitFor(BOOL (^condition)(void)) {
  NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:3.0];
  while (!condition() && [deadline timeIntervalSinceNow] > 0) {
    [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.01]];
  }
}
static NSBundle *makeBundle(NSString *name, id key) {
  NSString *dir = [NSTemporaryDirectory() stringByAppendingPathComponent:[name stringByAppendingPathExtension:@"bundle"]];
  NSFileManager *fm = NSFileManager.defaultManager;
  [fm removeItemAtPath:dir error:NULL];
  if (![fm createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:NULL]) exit(2);
  NSMutableDictionary *plist = [@{@"CFBundleIdentifier":[@"org.lab." stringByAppendingString:name], @"CFBundlePackageType":@"BNDL"} mutableCopy];
  if (key) plist[@"UILaunchStoryboardName"]=key;
  if (![plist writeToFile:[dir stringByAppendingPathComponent:@"Info.plist"] atomically:YES]) exit(2);
  NSBundle *bundle = [NSBundle bundleWithPath:dir];
  if (!bundle) exit(2);
  return bundle;
}
int main(void) {
  @autoreleasepool {
    NSBundle *noKey = makeBundle(@"splash-no-key",nil);
    check(noKey.infoDictionary[@"UILaunchStoryboardName"]==nil && ![[[FlutterSplashScreenManager alloc] initWithBundle:noKey] loadDefaultSplashScreenView], "real bundle missing launch key");
    NSBundle *wrong = makeBundle(@"splash-wrong",@42);
    check([wrong.infoDictionary[@"UILaunchStoryboardName"] isEqual:@42] && ![[[FlutterSplashScreenManager alloc] initWithBundle:wrong] loadDefaultSplashScreenView], "real bundle nonstring launch key");
    NSBundle *missing = makeBundle(@"splash-missing",@"Nonexistent");
    FlutterSplashScreenManager *manager = [[FlutterSplashScreenManager alloc] initWithBundle:missing];
    check([missing.infoDictionary[@"UILaunchStoryboardName"] isEqual:@"Nonexistent"] && ![manager loadDefaultSplashScreenView], "real bundle missing storyboard and nib");
    UIView *parent = [[UIView alloc] initWithFrame:CGRectMake(0,0,100,80)];
    [manager installSplashScreenViewAsSubviewOf:parent];
    check(parent.subviews.count==0, "empty install is noop");
    __block NSUInteger immediate=0;
    [manager removeSplashScreenWithCompletion:^{ immediate++; }];
    check(immediate==1, "empty removal invokes completion synchronously exactly once");
    UIView *view = [UIView new];
    manager.splashScreenView = view;
    check(manager.splashScreenView==view && view.autoresizingMask==(UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight), "strong property and flexible mask");
    view.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin;
    manager.splashScreenView = view;
    check(view.autoresizingMask==UIViewAutoresizingFlexibleLeftMargin, "same identity assignment is noop");
    manager.splashScreenView = nil;
    check(manager.splashScreenView==nil, "nil assignment clears immediately");
    waitFor(^BOOL{ return view.alpha==0; });
    UIView *installed = [UIView new];
    manager.splashScreenView=installed;
    [manager installSplashScreenViewAsSubviewOf:parent];
    check(installed.superview==parent && CGRectEqualToRect(installed.frame,parent.bounds), "real UIKit installation uses parent bounds");
    __block NSUInteger done=0;
    __block BOOL removedBeforeCompletion=NO;
    [manager removeSplashScreenWithCompletion:^{ done++; removedBeforeCompletion=(installed.superview==nil); }];
    check(manager.splashScreenView==nil, "animated removal clears property immediately");
    // New view may be installed while old one's completion is pending.
    UIView *replacement = [UIView new];
    manager.splashScreenView=replacement;
    [manager installSplashScreenViewAsSubviewOf:parent];
    waitFor(^BOOL{ return done==1; });
    check(done==1 && removedBeforeCompletion && installed.alpha==0 && installed.superview==nil, "real fade completion and removal ordering");
    check(manager.splashScreenView==replacement && replacement.superview==parent, "old completion does not clear new view");
    manager.splashScreenView=nil;
    waitFor(^BOOL{ return replacement.superview==nil; });
    check(replacement.superview==nil && replacement.alpha==0, "nil setter fades and removes actual installed view");
    puts("SPLASH_SCREEN_MANAGER_COMPATIBILITY_TEST_PASS");
  }
  return 0;
}
