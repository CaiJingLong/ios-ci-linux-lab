#import <Flutter/Flutter.h>
#import <UIKit/UIKit.h>
#import <Foundation/Foundation.h>

@interface LabPlugin : NSObject<FlutterPlugin>
@end

@implementation LabPlugin
+ (void)registerWithRegistrar:(NSObject<FlutterPluginRegistrar> *)registrar {
    FlutterMethodChannel *channel =
        [FlutterMethodChannel methodChannelWithName:@"ios_ci_linux_lab" binaryMessenger:[registrar messenger]];
    LabPlugin *instance = [LabPlugin new];
    [registrar addMethodCallDelegate:instance channel:channel];
}
- (void)handleMethodCall:(FlutterMethodCall *)call result:(FlutterResult)result {
    if ([call.method isEqualToString:@"imageDimensions"]) {
        UIGraphicsImageRendererFormat *format = [UIGraphicsImageRendererFormat defaultFormat];
        format.scale = 1;
        UIGraphicsImageRenderer *renderer = [[UIGraphicsImageRenderer alloc] initWithSize:CGSizeMake(12, 8) format:format];
        UIImage *image = [renderer imageWithActions:^(UIGraphicsImageRendererContext *context) {
            [[UIColor redColor] setFill];
            [context fillRect:CGRectMake(0, 0, 12, 8)];
        }];
        result(@{ @"width": @(image.size.width), @"height": @(image.size.height) });
    } else {
        result(FlutterMethodNotImplemented);
    }
}
@end

void RegisterLabPlugin(NSObject<FlutterPluginRegistry> *registry) {
    [LabPlugin registerWithRegistrar:[registry registrarForPlugin:@"LabPlugin"]];
}
