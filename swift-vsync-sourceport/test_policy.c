// Independent assertions for the exact policy used by the Objective-C port.
#include "FlutterVSyncPolicy.h"
#include <stdio.h>
#include <stdlib.h>
static int tests;
static void check(int condition, const char* name) {
  if (!condition) { fprintf(stderr, "FAIL: %s\n", name); exit(1); }
  tests++;
  printf("PASS: %s\n", name);
}
static int near(double a, double b) { return fabs(a-b) < 1e-8; }
int main(void) {
  check(FlutterVSyncEffectiveRate(0) == 60, "zero refresh falls back");
  check(FlutterVSyncEffectiveRate(-12) == 60, "negative rate falls back");
  check(FlutterVSyncEffectiveRate(NAN) == 60, "NaN getter falls back");
  check(FlutterVSyncEffectiveRate(120) == 120, "valid rate retained");
  FlutterVSyncFrameRange r = FlutterVSyncRequestedRange(120);
  check(r.minimum == 60 && r.maximum == 120 && r.preferred == 120, "120 Hz range");
  r = FlutterVSyncRequestedRange(144);
  check(r.minimum == 72 && r.maximum == 144 && r.preferred == 144, "144 Hz range");
  r = FlutterVSyncRequestedRange(0);
  check(r.minimum == 60 && r.maximum == 60 && r.preferred == 60, "zero range floor");
  r = FlutterVSyncRequestedRange(30);
  check(r.minimum == 60 && r.maximum == 60 && r.preferred == 60, "sub-60 range floor");
  FlutterVSyncFrame f = FlutterVSyncNormalizeFrame(0,0,5,60);
  check(f.start == 5 && near(f.target,5+1.0/60), "first paused frame timestamp fallback");
  f = FlutterVSyncNormalizeFrame(7,0,5,120);
  check(f.start == 7 && near(f.target,7+1.0/120), "zero target timestamp fallback");
  f = FlutterVSyncNormalizeFrame(7,6,5,120);
  check(f.start == 7 && near(f.target,7+1.0/120), "retrograde target fallback");
  f = FlutterVSyncNormalizeFrame(7,7,5,120);
  check(near(f.target,7+1.0/120), "equal target fallback");
  f = FlutterVSyncNormalizeFrame(0,0,5,0);
  check(near(f.target,5+1.0/60) && isfinite(f.target), "zero-rate no division by zero");
  f = FlutterVSyncNormalizeFrame(0,0,5,-1);
  check(near(f.target,5+1.0/60), "negative-rate finite fallback");
  f = FlutterVSyncNormalizeFrame(7,7.025,8,120);
  check(f.start == 7 && f.target == 7.025, "valid frame and duration unchanged");
  check(FlutterVSyncUpdatedRate(f,120)==40, "actual 40 Hz rate");
  f = (FlutterVSyncFrame){5,5+1.0/59.998};
  check(FlutterVSyncUpdatedRate(f,120)==60, "59.998 Hz rounding");
  f = (FlutterVSyncFrame){5,5+1.0/60.004};
  check(FlutterVSyncUpdatedRate(f,120)==60, "60.004 Hz rounding");
  f = (FlutterVSyncFrame){5,5+1.0/119.995};
  check(FlutterVSyncUpdatedRate(f,60)==120, "119.995 Hz rounding");
  f = (FlutterVSyncFrame){5,5};
  check(FlutterVSyncUpdatedRate(f,120)==120, "zero duration does not override rate");
  f = (FlutterVSyncFrame){5,4};
  check(FlutterVSyncUpdatedRate(f,120)==120, "negative duration does not override rate");
  for(int hz=15;hz<=144;hz++) {
    f = FlutterVSyncNormalizeFrame(5,5+1.0/hz,9,60);
    if (FlutterVSyncUpdatedRate(f,60)!=hz) return 2;
  }
  check(1,"all integer refresh rates 15 through 144");
  printf("VSync timing policy: %d assertions passed\n",tests);
  return 0;
}
