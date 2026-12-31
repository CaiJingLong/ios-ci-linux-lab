#pragma once
#import <Foundation/Foundation.h>
#include <stdint.h>
// Source port of exact Flutter ConnectionCollection.swift @objc interface.
// Same positive Int64 IDs, one active ID per channel, platform-thread-only.
@interface FlutterConnectionCollection : NSObject
- (int64_t)acquireConnectionForChannel:(NSString*)channel;
- (NSString*)cleanupConnectionWithID:(int64_t)connectionID;
+ (int64_t)makeErrorConnectionWithErrorCode:(int64_t)errorCode;
@end
