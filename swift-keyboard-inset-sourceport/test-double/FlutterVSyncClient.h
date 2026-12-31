// Host-test only dependency double; genuine prior VSync native object is separate.
#import <Foundation/Foundation.h>
#import "FlutterFMLTaskRunner.h"
#import <QuartzCore/QuartzCore.h>
@interface FlutterVSyncClient : NSObject
@property(nonatomic) BOOL allowPauseAfterVsync;
@property(nonatomic) BOOL awaited;
@property(nonatomic) BOOL invalidated;
@property(nonatomic) BOOL variable;
@property(nonatomic) double rate;
- (instancetype)initWithTaskRunner:(FlutterFMLTaskRunner*)taskRunner
      isVariableRefreshRateEnabled:(BOOL)enabled
                    maxRefreshRate:(double)rate
                          callback:(void (^)(CFTimeInterval,CFTimeInterval))callback;
- (void)await;
- (void)invalidate;
@end
