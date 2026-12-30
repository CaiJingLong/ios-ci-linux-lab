// Experimental Objective-C bridge for Flutter's Logger.swift at 95122026668d749d712dbdb069255e7385e5029f.
// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by the BSD-style license in UPSTREAM-LICENSE.
#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

typedef NS_ENUM(NSInteger, FlutterLogLevel) {
  FlutterLogLevelInfo = 0,
  FlutterLogLevelWarning = 1,
  FlutterLogLevelError = 2,
  FlutterLogLevelImportant = 3,
  FlutterLogLevelFatal = 4,
};

@protocol FlutterOutputWriter
- (void)writeLineWithLevel:(FlutterLogLevel)level :(NSString *)message;
@end

__attribute__((objc_subclassing_restricted))
@interface FlutterLogger : NSObject
@property(class, nonatomic, strong) id<FlutterOutputWriter> outputWriter;
@property(class, nonatomic) FlutterLogLevel logLevel;
+ (void)logInfo:(NSString *)message;
+ (void)logWarning:(NSString *)message;
+ (void)logError:(NSString *)message;
+ (void)logImportant:(NSString *)message;
+ (void)logFatal:(NSString *)message;
+ (void)logDirect:(NSString *)message;
@end

NS_ASSUME_NONNULL_END
