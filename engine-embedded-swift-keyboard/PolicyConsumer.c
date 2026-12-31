/* Diagnostic C consumer only; not a UIKit implementation.
 * A production Objective-C facade must supply real platform geometry/flags
 * at the required phase and perform native object/animation side effects.
 */
extern int flutter_keyboard_policy_should_ignore(int,int,int,int,int);
extern double flutter_keyboard_policy_multitasking_adjustment(int,int,int,double,double,double);
extern int flutter_keyboard_policy_attach_mode(int,int,int,int,int,double,double,double,double);
extern double flutter_keyboard_policy_inset(int,int,int,double,double);
extern int flutter_keyboard_policy_animation_transition(int,double,double,double,double,double,int,int,int);

typedef struct {
  int willHide, willChange, frameZero, frameEmpty, differentView;
  int delegatePresent, viewLoaded, slideOrStage, screenPresent;
  int showing, vsyncPresent, springPresent;
  double screenHeight, keyboardBottom, convertedViewBottom;
  double adjustedIntersectionHeight, adjustedIntersectionWidth, adjustedKeyboardBottom;
  double originalKeyboardIntersectionHeight, scale;
  double duration, targetInset, beginY, endY;
} PolicyFixture;

typedef struct {
  int ignore, mode, action;
  double adjustment, inset;
} PolicyResult;

int flutter_native_keyboard_policy_probe(const PolicyFixture *f, PolicyResult *r) {
  if (!f || !r) return 0;
  r->ignore = flutter_keyboard_policy_should_ignore(f->willHide, f->willChange, f->frameZero, f->frameEmpty, f->differentView);
  r->adjustment = flutter_keyboard_policy_multitasking_adjustment(f->delegatePresent,f->viewLoaded,f->slideOrStage,f->screenHeight,f->keyboardBottom,f->convertedViewBottom);
  r->mode = flutter_keyboard_policy_attach_mode(f->delegatePresent,f->willHide,f->frameZero,f->frameEmpty,f->screenPresent,f->adjustedIntersectionHeight,f->adjustedIntersectionWidth,f->adjustedKeyboardBottom,f->screenHeight);
  r->inset = flutter_keyboard_policy_inset(r->mode,f->delegatePresent,f->viewLoaded,f->originalKeyboardIntersectionHeight,f->scale);
  r->action = flutter_keyboard_policy_animation_transition(r->mode,r->inset,f->duration,f->targetInset,f->beginY,f->endY,f->showing,f->vsyncPresent,f->springPresent);
  return 1;
}

#ifdef HOST_TEST
#include <assert.h>
#include <stdio.h>
int main(void) {
  PolicyFixture f = {
    .willChange=1,.delegatePresent=1,.viewLoaded=1,.slideOrStage=1,.screenPresent=1,
    .screenHeight=2532.,.keyboardBottom=2512.,.convertedViewBottom=2512.,
    .adjustedIntersectionHeight=300.,.adjustedIntersectionWidth=1150.,.adjustedKeyboardBottom=2532.,
    .originalKeyboardIntersectionHeight=300.,.scale=3.,.duration=0.25,.targetInset=0.,.beginY=2532.,.endY=2212.
  };
  PolicyResult r;
  assert(flutter_native_keyboard_policy_probe(&f,&r)==1);
  assert(r.ignore==0 && r.mode==1 && r.action==3 && r.adjustment==20. && r.inset==900.);
  f.showing=1;f.vsyncPresent=1;f.springPresent=1;f.targetInset=700.;
  assert(flutter_native_keyboard_policy_probe(&f,&r)==1 && r.action==5 && r.inset==900.);
  f.willHide=1;f.duration=0;
  assert(flutter_native_keyboard_policy_probe(&f,&r)==1 && r.mode==0 && r.inset==0. && r.action==1);
  assert(flutter_native_keyboard_policy_probe(0,&r)==0);
  assert(flutter_native_keyboard_policy_probe(&f,0)==0);
  puts("HOST_C_ABI_POLICY 3 complete results + 2 null guards passed");
}
#endif
