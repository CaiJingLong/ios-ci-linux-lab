#import "FlutterLogger.h"
#import <stdio.h>

@interface FatalRecordingWriter : NSObject <FlutterOutputWriter>
@end
@implementation FatalRecordingWriter
- (void)writeLineWithLevel:(FlutterLogLevel)level :(NSString *)line {
  if (level == FlutterLogLevelFatal && [line isEqualToString:@"fatal-probe"]) {
    fprintf(stderr, "FLUTTER_FATAL_WRITER_RECEIVED_EXPECTED_MESSAGE\n");
    fflush(stderr);
  }
}
@end
int main(void) {
  @autoreleasepool {
    FlutterLogger.outputWriter = [[FatalRecordingWriter alloc] init];
    FlutterLogger.logLevel = FlutterLogLevelFatal;
    [FlutterLogger logFatal:@"fatal-probe"];
    fputs("UNEXPECTED_RETURN_FROM_FLUTTER_FATAL\n", stderr);
  }
  return 0;
}
