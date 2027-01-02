// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license found in Flutter LICENSE.
// Source-derived Translation container semantics from pinned Flutter TranslateViewController.swift.
// Independent source-only Linux port; public ObjC declarations only, providers are actual UIKit/Foundation.
// No Apple SDK header, copied provider implementation, or invented provider class definition.
typedef _Bool BOOL;
typedef unsigned long NSUInteger;
typedef unsigned short unichar;
typedef struct CGPoint {double x,y;} CGPoint;
typedef struct CGSize {double width,height;} CGSize;
typedef struct CGRect {CGPoint origin; CGSize size;} CGRect;
typedef struct _NSRange {NSUInteger location,length;} NSRange;
#define nil ((id)0)
#define NO ((BOOL)0)
#define YES ((BOOL)1)
@class NSString, NSCoder, NSBundle, UIView, UIViewController, UIColor, NSLayoutConstraint, NSLayoutAnchor, NSArray;
__attribute__((objc_root_class))
@interface NSObject
+ (instancetype)alloc;
- (instancetype)init;
- (id)copy;
@end
@interface NSString : NSObject
@property(readonly) NSUInteger length;
- (void)getCharacters:(unichar *)buffer range:(NSRange)range;
@end
@interface NSArray : NSObject
+ (instancetype)arrayWithObjects:(const id [])objects count:(NSUInteger)count;
@end
@interface NSLayoutAnchor : NSObject
- (NSLayoutConstraint *)constraintEqualToAnchor:(NSLayoutAnchor *)anchor;
@end
@interface NSLayoutConstraint : NSObject
+ (void)activateConstraints:(NSArray *)constraints;
@end
@interface UIColor : NSObject
+ (UIColor *)clearColor;
@end
@interface UIView : NSObject
@property(nonatomic) BOOL translatesAutoresizingMaskIntoConstraints;
@property(nonatomic,strong) UIColor *backgroundColor;
@property(readonly) NSLayoutAnchor *topAnchor;
@property(readonly) NSLayoutAnchor *bottomAnchor;
@property(readonly) NSLayoutAnchor *leadingAnchor;
@property(readonly) NSLayoutAnchor *trailingAnchor;
- (void)addSubview:(UIView *)view;
- (void)removeFromSuperview;
@end
@interface UIViewController : NSObject
- (instancetype)initWithNibName:(NSString *)name bundle:(NSBundle *)bundle;
- (instancetype)initWithCoder:(NSCoder *)coder;
- (void)viewDidLoad;
@property(nonatomic,strong) UIView *view;
- (void)addChildViewController:(UIViewController *)child;
- (void)willMoveToParentViewController:(UIViewController *)parent;
- (void)didMoveToParentViewController:(UIViewController *)parent;
- (void)removeFromParentViewController;
@end
typedef struct dispatch_queue_s *dispatch_queue_t;
extern struct dispatch_queue_s _dispatch_main_q; // Public libdispatch main-queue inline accessor target.
extern void dispatch_async(dispatch_queue_t queue, void (^block)(void));
extern void *malloc(__SIZE_TYPE__);
extern void free(void *);
extern void abort(void) __attribute__((noreturn));
typedef void *(*ContextRetain)(void *);
typedef void (*ContextAction)(void *);
extern void *lab_translation_host_from_utf16(const unichar *, long, _Bool, double,double,double,double,void *,ContextRetain,ContextAction,ContextAction);

__attribute__((availability(ios,introduced=17.4)))
__attribute__((objc_subclassing_restricted))
@interface FlutterTranslateViewController : UIViewController {
@private
    NSString *_term;
    CGRect _popoverSourceRect;
    BOOL _hasRect;
}
- (instancetype)initWithTerm:(NSString *)term;
- (instancetype)initWithTerm:(NSString *)term popoverSourceRect:(CGRect)rect;
- (instancetype)initWithCoder:(NSCoder *)coder __attribute__((unavailable));
- (instancetype)initWithNibName:(NSString *)name bundle:(NSBundle *)bundle __attribute__((unavailable));
@end

@interface LabTranslationDismissalBox : NSObject
@property(nonatomic,weak) FlutterTranslateViewController *owner;
@end
@implementation LabTranslationDismissalBox
@end
static void *retainContext(void *context) {
    return (__bridge_retained void *)(__bridge id)context;
}
static void releaseContext(void *context) {
    id owned __attribute__((unused)) = (__bridge_transfer id)context;
}
static void dismissContext(void *context) {
    LabTranslationDismissalBox *box = (__bridge LabTranslationDismissalBox *)context;
    // The queued block retains the box, not the controller; controller remains weak.
    dispatch_async(&_dispatch_main_q, ^{
        FlutterTranslateViewController *owner = box.owner;
        if (owner == nil) return;
        [owner willMoveToParentViewController:nil];
        [owner.view removeFromSuperview];
        [owner removeFromParentViewController];
    });
}
@implementation FlutterTranslateViewController
- (instancetype)initWithTerm:(NSString *)term {
    self = [super initWithNibName:nil bundle:nil];
    if (self) { _term = [term copy]; _hasRect = NO; }
    return self;
}
- (instancetype)initWithTerm:(NSString *)term popoverSourceRect:(CGRect)rect {
    self = [super initWithNibName:nil bundle:nil];
    if (self) { _term = [term copy]; _popoverSourceRect = rect; _hasRect = YES; }
    return self;
}
- (instancetype)initWithCoder:(NSCoder *)coder {
    (void)coder;
    abort();
}
- (instancetype)initWithNibName:(NSString *)name bundle:(NSBundle *)bundle {
    // Official Swift compiler emits an unavailable trapping override (actual stock IMP0xa5ac ->0xa580 -> BRK).
    (void)name; (void)bundle;
    abort();
}
- (void)viewDidLoad {
    [super viewDidLoad];
    if (__builtin_available(iOS 17.4, *)) {
        NSUInteger length = _term.length;
        if (length > (__LONG_MAX__) || length > ((__SIZE_TYPE__)-1)/sizeof(unichar)) abort();
        unichar *buffer = length ? malloc(length*sizeof(unichar)) : 0;
        if (length && !buffer) abort();
        if (length) [_term getCharacters:buffer range:(NSRange){0,length}];
        LabTranslationDismissalBox *box = [[LabTranslationDismissalBox alloc] init];
        box.owner = self;
        void *result = lab_translation_host_from_utf16(buffer,(long)length,_hasRect,_popoverSourceRect.origin.x,_popoverSourceRect.origin.y,_popoverSourceRect.size.width,_popoverSourceRect.size.height,(__bridge void *)box,retainContext,releaseContext,dismissContext);
        free(buffer);
        if (!result) return; // Real weak provider is absent; do not create a fake UI.
        UIViewController *host = (__bridge_transfer UIViewController *)result;
        host.view.backgroundColor = [UIColor clearColor];
        [self addChildViewController:host];
        [self.view addSubview:host.view];
        host.view.translatesAutoresizingMaskIntoConstraints = NO;
        [NSLayoutConstraint activateConstraints:@[
            [host.view.topAnchor constraintEqualToAnchor:self.view.topAnchor],
            [host.view.bottomAnchor constraintEqualToAnchor:self.view.bottomAnchor],
            [host.view.leadingAnchor constraintEqualToAnchor:self.view.leadingAnchor],
            [host.view.trailingAnchor constraintEqualToAnchor:self.view.trailingAnchor]
        ]];
        [host didMoveToParentViewController:self];
    }
}
@end
