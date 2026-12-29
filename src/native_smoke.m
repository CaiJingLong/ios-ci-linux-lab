#import <Foundation/Foundation.h>
#import <CoreGraphics/CoreGraphics.h>
#include <stdint.h>
#include <stdio.h>

static int failures = 0;
static void check(BOOL ok, const char *name) {
    printf("%s: %s\n", ok ? "PASS" : "FAIL", name);
    if (!ok) failures++;
}

int main(void) {
    @autoreleasepool {
        NSString *s = @"Hello";
        check([s length] == 5, "Foundation NSString length");
        check([[s uppercaseString] isEqualToString:@"HELLO"], "Foundation NSString uppercase");
        NSString *unicode = @"\U0001F600";
        check([unicode length] == 2, "Foundation UTF-16 surrogate pair");

        uint8_t rgba[16] = {0};
        CGColorSpaceRef space = CGColorSpaceCreateDeviceRGB();
        if (!space) {
            check(NO, "CoreGraphics RGB colorspace");
            return 1;
        }
        CGContextRef context = CGBitmapContextCreate(rgba, 2, 2, 8, 8, space,
             kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big);
        CGColorSpaceRelease(space);
        if (!context) {
            check(NO, "CoreGraphics bitmap context");
            return 1;
        }
        CGContextSetRGBFillColor(context, 1, 0, 0, 1);
        CGContextFillRect(context, CGRectMake(0, 0, 2, 2));
        CGContextFlush(context);
        BOOL red = YES;
        for (int i = 0; i < 16; i += 4)
            if (rgba[i] != 255 || rgba[i+1] != 0 || rgba[i+2] != 0 || rgba[i+3] != 255) red = NO;
        check(red, "CoreGraphics 2x2 red RGBA pixels");
        CGImageRef image = CGBitmapContextCreateImage(context);
        check(image && CGImageGetWidth(image) == 2 && CGImageGetHeight(image) == 2,
              "CoreGraphics image dimensions");
        if (image) CGImageRelease(image);
        CGContextRelease(context);
        if (failures == 0) puts("ISIM_NATIVE_SMOKE_PASS (5 checks)");
        return failures != 0;
    }
}
