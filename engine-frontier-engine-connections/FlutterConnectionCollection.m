#import "FlutterConnectionCollection.h"
@implementation FlutterConnectionCollection {
  int64_t _counter;
  NSMutableDictionary<NSString*, NSNumber*>* _connections;
}
- (instancetype)init {
  if (self = [super init]) {
    _counter = 0;
    _connections = [NSMutableDictionary dictionary];
  }
  return self;
}
- (int64_t)acquireConnectionForChannel:(NSString*)channel {
  // Swift Int64 arithmetic traps on overflow rather than wrapping.
  if (_counter == INT64_MAX) {
    __builtin_trap();
  }
  _counter += 1;
  _connections[channel] = @(_counter);
  return _counter;
}
- (NSString*)cleanupConnectionWithID:(int64_t)connectionID {
  if (connectionID <= 0) {
    return @"";
  }
  for (NSString* channel in [_connections allKeys]) {
    if ([_connections[channel] longLongValue] == connectionID) {
      [_connections removeObjectForKey:channel];
      return channel;
    }
  }
  return @"";
}
+ (int64_t)makeErrorConnectionWithErrorCode:(int64_t)errorCode {
  // Swift abs(Int64.min) traps: preserve the original overflow boundary.
  if (errorCode == INT64_MIN) {
    __builtin_trap();
  }
  return errorCode < 0 ? -errorCode : errorCode;
}
@end
