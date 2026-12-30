// Lab port of Flutter's ConnectionCollection.swift (engine 95122026668d749d712dbdb069255e7385e5029f).
// Copyright 2013 The Flutter Authors. BSD-style license in Flutter's LICENSE.
#import "FlutterConnectionCollection.h"

// Swift String equality is canonical-equivalence aware. Foundation's public
// NFC normalization provides a canonical dictionary lookup key; retain the
// first spelling of the channel to return it on cleanup.
@interface NSString (LabPublicCanonicalMapping)
- (NSString *)precomposedStringWithCanonicalMapping;
@end

@implementation FlutterConnectionCollection {
  int64_t _counter;
  NSMutableDictionary *_connections;
  NSMutableDictionary *_channels;
}
- (instancetype)init {
  self = [super init];
  if (self) {
    _counter = 0;
    _connections = [[NSMutableDictionary alloc] init];
    _channels = [[NSMutableDictionary alloc] init];
  }
  return self;
}

- (int64_t)acquireConnectionForChannel:(NSString *)channel {
  // Match Swift's checked Int64 addition rather than signed-overflow UB.
  if (_counter == INT64_MAX) __builtin_trap();
  ++_counter;
  NSString *key = [channel precomposedStringWithCanonicalMapping];
  if (![_connections objectForKey:key]) {
    [_channels setObject:[channel copy] forKey:key];
  }
  [_connections setObject:[NSNumber numberWithLongLong:_counter] forKey:key];
  return _counter;
}

- (NSString *)cleanupConnectionWithID:(int64_t)connectionID {
  if (connectionID <= 0) return @"";
  NSString *matchedKey = nil;
  // Do not mutate the dictionary during enumeration.
  for (NSString *key in _connections) {
    if ([[_connections objectForKey:key] longLongValue] == connectionID) {
      matchedKey = key;
      break;
    }
  }
  if (!matchedKey) return @"";
  NSString *channel = [_channels objectForKey:matchedKey];
  [_connections removeObjectForKey:matchedKey];
  [_channels removeObjectForKey:matchedKey];
  return channel;
}

+ (int64_t)makeErrorConnectionWithErrorCode:(int64_t)errorCode {
  // Swift abs(Int64.min) traps; do not silently wrap.
  if (errorCode == INT64_MIN) __builtin_trap();
  return errorCode < 0 ? -errorCode : errorCode;
}
@end
