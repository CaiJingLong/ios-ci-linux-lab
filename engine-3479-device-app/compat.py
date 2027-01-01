import pathlib,sys,re
system=pathlib.Path(sys.argv[1])/'System/Library/Frameworks'
u=system/'UIKit.framework/Headers/UIKit.h';u.write_text(u.read_text()+"\n#import <CoreVideo/CoreVideo.h>\n@class UIUserNotificationSettings, UILocalNotification;\n#ifndef NS_EXTENSION_UNAVAILABLE_IOS\n#define NS_EXTENSION_UNAVAILABLE_IOS(reason) __attribute__((availability(ios_app_extension, unavailable, message=reason)))\n#endif\n")
c=system/'CoreMedia.framework/Headers/CoreMedia.h';c.write_text(c.read_text()+"\n#include <CoreVideo/CVPixelBuffer.h>\n")
un=system/'UserNotifications.framework/Headers';s=(un/'UserNotifications.h').read_text();assert 'UNUserNotificationCenter.h' not in s and all(x in s for x in ('willPresentNotification:', 'didReceiveNotificationResponse:', 'openSettingsForNotification:', 'UNNotificationPresentationOptionBanner'))
p=un/'UNUserNotificationCenter.h';assert not p.exists();p.write_text('#pragma once\n#import <UserNotifications/UserNotifications.h>\n')
