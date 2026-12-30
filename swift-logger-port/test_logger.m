// Semantic tests against the real open-source isim compatibility runtime.
#import "FlutterLogger.h"
#import "flutter/shell/platform/darwin/common/framework/Source/FlutterBinaryMessengerRelay.h"
#import <dispatch/dispatch.h>
#import <stdio.h>
#import <stdlib.h>
#import <syslog.h>

@interface FlutterLogger (Testing)
+ (FlutterLogger *)shared;
@property(nonatomic, strong) id<FlutterOutputWriter> outputWriter;
@property(nonatomic) FlutterLogLevel logLevel;
- (instancetype)initWithOutputWriter:(id<FlutterOutputWriter>)writer logLevel:(FlutterLogLevel)level;
- (void)logAtLevel:(FlutterLogLevel)level messageProvider:(NSString *(^)(void))provider;
@end

@interface RecordingWriter : NSObject <FlutterOutputWriter>
@property(nonatomic) NSInteger count;
@property(nonatomic) FlutterLogLevel lastLevel;
@property(nonatomic, copy) NSString *lastLine;
@property(nonatomic) BOOL unexpected;
@end
@implementation RecordingWriter
- (void)writeLineWithLevel:(FlutterLogLevel)level :(NSString *)message {
  self.count++;
  self.lastLevel = level;
  self.lastLine = message;
  if (level < FlutterLogLevelInfo || level > FlutterLogLevelFatal || !message) self.unexpected = YES;
}
@end

@interface TestTaskQueue : NSObject <FlutterTaskQueue>
@end
@implementation TestTaskQueue
@end

@interface TestMessenger : NSObject <FlutterBinaryMessenger>
@property(nonatomic) NSInteger sends;
@property(nonatomic) NSInteger plainHandlers;
@property(nonatomic) NSInteger queuedHandlers;
@property(nonatomic) NSInteger cleanups;
@property(nonatomic) NSInteger queues;
@property(nonatomic, strong) TestTaskQueue *queue;
@end
@implementation TestMessenger
- (instancetype)init {
  self = [super init];
  if (self) self.queue = [[TestTaskQueue alloc] init];
  return self;
}
- (void)sendOnChannel:(NSString *)channel message:(NSData *)message {
  self.sends++;
}
- (void)sendOnChannel:(NSString *)channel message:(NSData *)message binaryReply:(FlutterBinaryReply)reply {
  self.sends++;
  if (reply) reply(message);
}
- (NSObject<FlutterTaskQueue> *)makeBackgroundTaskQueue {
  self.queues++;
  return self.queue;
}
- (FlutterBinaryMessengerConnection)setMessageHandlerOnChannel:(NSString *)channel binaryMessageHandler:(FlutterBinaryMessageHandler)handler {
  self.plainHandlers++;
  return 42;
}
- (FlutterBinaryMessengerConnection)setMessageHandlerOnChannel:(NSString *)channel binaryMessageHandler:(FlutterBinaryMessageHandler)handler taskQueue:(NSObject<FlutterTaskQueue> *)taskQueue {
  if (taskQueue == self.queue) self.queuedHandlers++;
  return 43;
}
- (void)cleanUpConnection:(FlutterBinaryMessengerConnection)connection {
  if (connection == 42) self.cleanups++;
}
@end

static void check(BOOL condition, const char *description) {
  if (!condition) {
    fprintf(stderr, "FAIL: %s\n", description);
    exit(1);
  }
  printf("PASS: %s\n", description);
}

int main(void) {
  @autoreleasepool {
    // Do not replace or mock the default production writer before exercising it.
    openlog("flutter-logger-port-test", LOG_PERROR, LOG_USER);
    [FlutterLogger logInfo:@"FLUTTER_LOGGER_REAL_SYSLOG_MARKER percent %s literal"];
    closelog();
    check(FlutterLogger.logLevel == FlutterLogLevelInfo && FlutterLogger.shared == FlutterLogger.shared,
          "singleton default level");

    RecordingWriter *a = [[RecordingWriter alloc] init];
    FlutterLogger.outputWriter = a;
    FlutterLogger.logLevel = FlutterLogLevelWarning;
    [FlutterLogger logInfo:@"hidden"];
    check(a.count == 0, "below-threshold static message filtered");
    [FlutterLogger logWarning:@"warning"];
    check(a.count == 1 && a.lastLevel == FlutterLogLevelWarning && [a.lastLine isEqualToString:@"warning"],
          "message at threshold written exactly");
    [FlutterLogger logError:@"error"];
    check(a.count == 2 && a.lastLevel == FlutterLogLevelError && [a.lastLine isEqualToString:@"error"],
          "message above threshold written exactly");
    FlutterLogger.logLevel = FlutterLogLevelError;
    [FlutterLogger logImportant:@"important"];
    check(a.count == 3 && a.lastLevel == FlutterLogLevelImportant, "important passes error level");
    FlutterLogger.logLevel = FlutterLogLevelFatal;
    [FlutterLogger logDirect:@"direct"];
    check(a.count == 4 && a.lastLevel == FlutterLogLevelImportant && [a.lastLine isEqualToString:@"direct"],
          "direct logging bypasses all thresholds");

    RecordingWriter *b = [[RecordingWriter alloc] init];
    FlutterLogger *instance = [[FlutterLogger alloc] initWithOutputWriter:b logLevel:FlutterLogLevelWarning];
    __block BOOL evaluated = NO;
    [instance logAtLevel:FlutterLogLevelInfo messageProvider:^{ evaluated = YES; return @"hidden"; }];
    check(!evaluated && b.count == 0, "below-threshold lazy provider not evaluated");
    [instance logAtLevel:FlutterLogLevelWarning messageProvider:^{ evaluated = YES; return @"lazy"; }];
    check(evaluated && b.count == 1 && [b.lastLine isEqualToString:@"lazy"], "accepted provider evaluated and written");

    FlutterLogger.logLevel = FlutterLogLevelInfo;
    [FlutterLogger.shared logAtLevel:FlutterLogLevelWarning messageProvider:^{
      // Upstream evaluates outside its lock. Reentering and changing writer must not deadlock.
      FlutterLogger.outputWriter = b;
      FlutterLogger.logLevel = FlutterLogLevelError;
      return @"reentrant";
    }];
    check(FlutterLogger.outputWriter == b && FlutterLogger.logLevel == FlutterLogLevelError &&
          a.count == 4 && b.count == 2 && [b.lastLine isEqualToString:@"reentrant"],
          "lazy provider reenters and writes current writer after evaluation");

    RecordingWriter *threadWriter = [[RecordingWriter alloc] init];
    FlutterLogger.outputWriter = threadWriter;
    dispatch_group_t group = dispatch_group_create();
    dispatch_queue_t queue = dispatch_get_global_queue(QOS_CLASS_DEFAULT, 0);
    for (int i = 0; i < 4; ++i) {
      dispatch_group_async(group, queue, ^{
        @autoreleasepool {
          for (int j = 0; j < 1000; ++j) {
            FlutterLogger.logLevel = j % 2 ? FlutterLogLevelWarning : FlutterLogLevelInfo;
            [FlutterLogger logDirect:@"concurrent"];
          }
        }
      });
    }
    check(dispatch_group_wait(group, dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC)) == 0 &&
          threadWriter.count == 4000 && !threadWriter.unexpected &&
          (FlutterLogger.logLevel == FlutterLogLevelWarning || FlutterLogger.logLevel == FlutterLogLevelInfo),
          "four background writers and level mutation serialized without losses");

    // Exercise the actual upstream Relay, not a reimplementation. Its sole change at
    // build time is the import of the generated Swift umbrella -> this logger header.
    RecordingWriter *relayWriter = [[RecordingWriter alloc] init];
    FlutterLogger.outputWriter = relayWriter;
    FlutterLogger.logLevel = FlutterLogLevelWarning;
    TestMessenger *parent = [[TestMessenger alloc] init];
    FlutterBinaryMessengerRelay *relay = [[FlutterBinaryMessengerRelay alloc] initWithParent:parent];
    NSData *payload = [NSData dataWithBytes:"test" length:4];
    __block BOOL replyReceived = NO;
    @autoreleasepool {
      [relay sendOnChannel:@"live" message:payload];
      [relay sendOnChannel:@"live" message:payload binaryReply:^(NSData *reply) { replyReceived = [reply isEqualToData:payload]; }];
      NSObject<FlutterTaskQueue> *taskQueue = [relay makeBackgroundTaskQueue];
      FlutterBinaryMessengerConnection plain = [relay setMessageHandlerOnChannel:@"live" binaryMessageHandler:nil];
      FlutterBinaryMessengerConnection queued = [relay setMessageHandlerOnChannel:@"live" binaryMessageHandler:nil taskQueue:taskQueue];
      [relay cleanUpConnection:plain];
      check(parent.sends == 2 && replyReceived && parent.queues == 1 && taskQueue == parent.queue &&
            parent.plainHandlers == 1 && plain == 42 && parent.queuedHandlers == 1 && queued == 43 &&
            parent.cleanups == 1 && relayWriter.count == 0, "actual live Relay forwards all operations without a warning");
    }
    // Weak property loads in the live calls may autorelease retained temporaries.
    // Drain those before dropping the only owner.
    parent = nil;
    check(relay.parent == nil, "actual upstream Relay retains parent weakly");
    replyReceived = NO;
    [relay sendOnChannel:@"dead" message:payload];
    [relay sendOnChannel:@"dead" message:payload binaryReply:^(NSData *reply) { replyReceived = YES; }];
    FlutterBinaryMessengerConnection deadPlain = [relay setMessageHandlerOnChannel:@"dead" binaryMessageHandler:nil];
    FlutterBinaryMessengerConnection deadQueued = [relay setMessageHandlerOnChannel:@"dead" binaryMessageHandler:nil taskQueue:nil];
    [relay cleanUpConnection:42];
    check([relay makeBackgroundTaskQueue] == nil && !replyReceived && deadPlain == -1 && deadQueued == -1 &&
          relayWriter.count == 5 && relayWriter.lastLevel == FlutterLogLevelWarning &&
          [relayWriter.lastLine isEqualToString:@"Communicating on a dead channel."],
          "actual dead Relay logs five genuine warnings and preserves return values");
    puts("FLUTTER_LOGGER_COMPATIBILITY_TEST_PASS");
  }
  return 0;
}
