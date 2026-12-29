// Experimental header-only compatibility for isim 0.36.0.
// The actual implementations are not supplied or simulated by this file.
#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <CoreVideo/CoreVideo.h>

// Flutter's legacy callback declarations require pointer types even in applications
// that never call those deprecated APIs. This declares names only, not classes,
// implementations or availability of their methods.
@class UIUserNotificationSettings, UILocalNotification;

#ifndef NS_EXTENSION_UNAVAILABLE_IOS
#define NS_EXTENSION_UNAVAILABLE_IOS(reason) __attribute__((availability(ios_app_extension, unavailable, message=reason)))
#endif
