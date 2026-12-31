// Independent declaration-only compile profile. Not an Apple SDK header or implementation.
// Apple public Objective-C API descriptions:
// https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate?language=objc
// Independent open-source binding reference: dotnet/macios src/usernotifications.cs
// Git blob b57e63815aa637ba9b881c5798d695060337689e (native unsigned enum + three selectors).
#pragma once
#import <Foundation/Foundation.h>
NS_ASSUME_NONNULL_BEGIN
@class UNUserNotificationCenter, UNNotification, UNNotificationResponse;
typedef NS_OPTIONS(NSUInteger, UNNotificationPresentationOptions) {
  UNNotificationPresentationOptionNone=0,
  UNNotificationPresentationOptionBadge=1UL<<0,
  UNNotificationPresentationOptionSound=1UL<<1,
  UNNotificationPresentationOptionAlert=1UL<<2,
  UNNotificationPresentationOptionList=1UL<<3,
  UNNotificationPresentationOptionBanner=1UL<<4
};
@protocol UNUserNotificationCenterDelegate <NSObject>
@optional
- (void)userNotificationCenter:(UNUserNotificationCenter*)center willPresentNotification:(UNNotification*)notification withCompletionHandler:(void (^)(UNNotificationPresentationOptions))completionHandler;
- (void)userNotificationCenter:(UNUserNotificationCenter*)center didReceiveNotificationResponse:(UNNotificationResponse*)response withCompletionHandler:(void (^)(void))completionHandler;
- (void)userNotificationCenter:(UNUserNotificationCenter*)center openSettingsForNotification:(nullable UNNotification*)notification;
@end
NS_ASSUME_NONNULL_END
