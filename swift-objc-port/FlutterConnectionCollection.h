// Lab port of Flutter's ConnectionCollection.swift (engine 95122026668d749d712dbdb069255e7385e5029f).
// Copyright 2013 The Flutter Authors. BSD-style license in Flutter's LICENSE.
#import <Foundation/Foundation.h>
#include <stdint.h>

@interface FlutterConnectionCollection : NSObject
- (int64_t)acquireConnectionForChannel:(NSString *)channel;
- (NSString *)cleanupConnectionWithID:(int64_t)connectionID;
+ (int64_t)makeErrorConnectionWithErrorCode:(int64_t)errorCode;
@end
