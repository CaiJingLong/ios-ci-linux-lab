// Explicit TEST-ONLY contract double; never used for device object.
// Actual native compilation uses exact current FlutterEngine.h/FlutterDartProject.h.
#import <Foundation/Foundation.h>
@interface FlutterDartProject : NSObject
@end
@interface FlutterEngine : NSObject
- (instancetype)initWithName:(NSString*)name project:(FlutterDartProject*)project
      allowHeadlessExecution:(BOOL)headless restorationEnabled:(BOOL)restore;
- (BOOL)run;
@end
