#import SPLASH_HEADER
void VerifySplashHeader(NSBundle *bundle, UIView *view, void (^completion)(void)) {
  FlutterSplashScreenManager *manager = [[FlutterSplashScreenManager alloc] initWithBundle:bundle];
  FlutterSplashScreenManager *defaultManager = [[FlutterSplashScreenManager alloc] init];
  (void)[defaultManager loadDefaultSplashScreenView];
  manager.splashScreenView=view;
  [manager installSplashScreenViewAsSubviewOf:view];
  (void)manager.splashScreenView;
  [manager removeSplashScreenWithCompletion:completion];
}
