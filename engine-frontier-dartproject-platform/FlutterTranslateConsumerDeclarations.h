#pragma once
// Declaration-only exact checked-in Flutter TranslateViewController.swift public consumer surface.
// No implementation: Translation/SwiftUI remain genuine missing runtime dependencies.
#import <UIKit/UIKit.h>
API_AVAILABLE(ios(17.4))
@interface FlutterTranslateViewController : UIViewController
- (instancetype)initWithTerm:(NSString*)term;
- (instancetype)initWithTerm:(NSString*)term popoverSourceRect:(CGRect)rect;
@end
