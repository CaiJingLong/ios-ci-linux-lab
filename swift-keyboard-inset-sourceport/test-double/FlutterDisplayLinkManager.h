// Host-test only dependency double.
#import <Foundation/Foundation.h>
@interface FlutterDisplayLinkManager : NSObject
@property(nonatomic) BOOL maxRefreshRateEnabledOnIPhone;
@property(nonatomic) double displayRefreshRate;
@end
