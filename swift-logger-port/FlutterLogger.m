// Experimental Objective-C bridge for Flutter's Logger.swift at 95122026668d749d712dbdb069255e7385e5029f.
// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by the BSD-style license in UPSTREAM-LICENSE.
#import "FlutterLogger.h"
#import <TargetConditionals.h>
#import <dispatch/dispatch.h>
#import <stdarg.h>
#import <stdio.h>
#import <stdlib.h>
#import <syslog.h>

@interface FlutterSyslogOutputWriter : NSObject <FlutterOutputWriter>
@end
@interface FlutterStdoutOutputWriter : NSObject <FlutterOutputWriter>
@end

static void FlutterWriteSyslog(int priority, const char *format, ...) {
  va_list args;
  va_start(args, format);
  vsyslog(priority, format, args);
  va_end(args);
}

@implementation FlutterSyslogOutputWriter
- (void)writeLineWithLevel:(FlutterLogLevel)level :(NSString *)message {
  // This intentionally uses LOG_ALERT for every level, as upstream does.
  FlutterWriteSyslog(LOG_ALERT, "%s", message.UTF8String);
}
@end

@implementation FlutterStdoutOutputWriter
- (void)writeLineWithLevel:(FlutterLogLevel)level :(NSString *)message {
  fputs(message.UTF8String, stdout);
  fputs("\n", stdout);
  fflush(stdout);
}
@end

@interface FlutterLogger ()
@property(nonatomic, readonly) NSLock *lock;
@property(nonatomic, strong) id<FlutterOutputWriter> outputWriter;
@property(nonatomic) FlutterLogLevel logLevel;
- (instancetype)initWithOutputWriter:(id<FlutterOutputWriter>)writer logLevel:(FlutterLogLevel)level;
- (void)logAtLevel:(FlutterLogLevel)level messageProvider:(NSString *(^)(void))provider;
- (void)logDirect:(NSString *)message;
@end

@implementation FlutterLogger {
  id<FlutterOutputWriter> _outputWriter;
  FlutterLogLevel _logLevel;
}

+ (FlutterLogger *)shared {
  static FlutterLogger *shared;
  static dispatch_once_t once;
  dispatch_once(&once, ^{ shared = [[FlutterLogger alloc] init]; });
  return shared;
}

- (instancetype)init {
#if TARGET_OS_IOS || TARGET_OS_IPHONE
  return [self initWithOutputWriter:[[FlutterSyslogOutputWriter alloc] init] logLevel:FlutterLogLevelInfo];
#elif TARGET_OS_OSX
  return [self initWithOutputWriter:[[FlutterStdoutOutputWriter alloc] init] logLevel:FlutterLogLevelInfo];
#else
#error This bridge's default writer is defined only for upstream's iOS and macOS platforms.
#endif
}

- (instancetype)initWithOutputWriter:(id<FlutterOutputWriter>)writer logLevel:(FlutterLogLevel)level {
  self = [super init];
  if (self) {
    _outputWriter = writer;
    _logLevel = level;
    _lock = [[NSLock alloc] init];
  }
  return self;
}

- (id<FlutterOutputWriter>)outputWriter {
  [self.lock lock];
  id<FlutterOutputWriter> writer = _outputWriter;
  [self.lock unlock];
  return writer;
}

- (void)setOutputWriter:(id<FlutterOutputWriter>)writer {
  [self.lock lock];
  _outputWriter = writer;
  [self.lock unlock];
}

- (FlutterLogLevel)logLevel {
  [self.lock lock];
  FlutterLogLevel level = _logLevel;
  [self.lock unlock];
  return level;
}

- (void)setLogLevel:(FlutterLogLevel)level {
  [self.lock lock];
  _logLevel = level;
  [self.lock unlock];
}

- (void)logAtLevel:(FlutterLogLevel)level messageProvider:(NSString *(^)(void))provider {
  if (level < self.logLevel) {
    return;
  }
  // Match Swift's autoclosure semantics: evaluate outside the lock, while writing
  // to whichever output writer is current after that evaluation under the lock.
  NSString *line = provider();
  [self.lock lock];
  [_outputWriter writeLineWithLevel:level :line];
  [self.lock unlock];
}

- (void)logDirect:(NSString *)message {
  [self.lock lock];
  [_outputWriter writeLineWithLevel:FlutterLogLevelImportant :message];
  [self.lock unlock];
}

+ (id<FlutterOutputWriter>)outputWriter { return self.shared.outputWriter; }
+ (void)setOutputWriter:(id<FlutterOutputWriter>)writer { self.shared.outputWriter = writer; }
+ (FlutterLogLevel)logLevel { return self.shared.logLevel; }
+ (void)setLogLevel:(FlutterLogLevel)level { self.shared.logLevel = level; }
+ (void)logInfo:(NSString *)message {
  [self.shared logAtLevel:FlutterLogLevelInfo messageProvider:^{ return message; }];
}
+ (void)logWarning:(NSString *)message {
  [self.shared logAtLevel:FlutterLogLevelWarning messageProvider:^{ return message; }];
}
+ (void)logError:(NSString *)message {
  [self.shared logAtLevel:FlutterLogLevelError messageProvider:^{ return message; }];
}
+ (void)logImportant:(NSString *)message {
  [self.shared logAtLevel:FlutterLogLevelImportant messageProvider:^{ return message; }];
}
+ (void)logFatal:(NSString *)message {
  [self.shared logAtLevel:FlutterLogLevelFatal messageProvider:^{ return message; }];
  abort();
}
+ (void)logDirect:(NSString *)message { [self.shared logDirect:message]; }
@end
