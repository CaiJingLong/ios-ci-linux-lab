// Compile this same call surface against the actual generated Swift header and the port header.
#import LOGGER_HEADER
_Static_assert(sizeof(FlutterLogLevel) == sizeof(NSInteger), "Swift Int ABI");
_Static_assert(FlutterLogLevelInfo == 0 && FlutterLogLevelWarning == 1 &&
               FlutterLogLevelError == 2 && FlutterLogLevelImportant == 3 &&
               FlutterLogLevelFatal == 4, "upstream severity values");

@interface LabHeaderProbeWriter : NSObject <FlutterOutputWriter>
@end
@implementation LabHeaderProbeWriter
- (void)writeLineWithLevel:(FlutterLogLevel)level :(NSString *)message {}
@end

void flutter_logger_call_surface(id<FlutterOutputWriter> writer, NSString *message, BOOL fatal) {
  // These exact spellings and argument types must compile for both declarations.
  FlutterLogger.outputWriter = writer;
  FlutterLogger.logLevel = FlutterLogLevelInfo;
  id<FlutterOutputWriter> current = FlutterLogger.outputWriter;
  [current writeLineWithLevel:FlutterLogger.logLevel :message];
  [FlutterLogger logInfo:message];
  [FlutterLogger logWarning:message];
  [FlutterLogger logError:message];
  [FlutterLogger logImportant:message];
  [FlutterLogger logDirect:message];
  if (fatal) [FlutterLogger logFatal:message];
}
