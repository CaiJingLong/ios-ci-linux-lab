// Copyright 2013 The Flutter Authors. All rights reserved.
// Use of this source code is governed by a BSD-style license that can be found in UPSTREAM-LICENSE.
// Experimental source port of the pure policy in VSyncClient.swift, Flutter 3.50.3.
#ifndef FLUTTER_VSYNC_POLICY_H_
#define FLUTTER_VSYNC_POLICY_H_
#include <math.h>

static const double kFlutterVSyncDefaultRate = 60.0;

static inline double FlutterVSyncEffectiveRate(double rate) {
  return rate > 0.0 ? rate : kFlutterVSyncDefaultRate;
}

typedef struct {
  double minimum, maximum, preferred;
} FlutterVSyncFrameRange;
static inline FlutterVSyncFrameRange FlutterVSyncRequestedRange(double requested) {
  // Swift max(requested, default) and max(max/2, default); preserve production
  // arithmetic for positive rates, including rates below the 60 Hz floor.
  double maximum = requested < kFlutterVSyncDefaultRate ? kFlutterVSyncDefaultRate : requested;
  double half = maximum / 2.0;
  double minimum = half < kFlutterVSyncDefaultRate ? kFlutterVSyncDefaultRate : half;
  return (FlutterVSyncFrameRange){minimum, maximum, maximum};
}

typedef struct {
  double start, target;
} FlutterVSyncFrame;
static inline FlutterVSyncFrame FlutterVSyncNormalizeFrame(double timestamp,
                                                          double targetTimestamp,
                                                          double now,
                                                          double currentRate) {
  if (timestamp == 0.0) timestamp = now;
  if (targetTimestamp <= timestamp) targetTimestamp = timestamp + 1.0 / FlutterVSyncEffectiveRate(currentRate);
  return (FlutterVSyncFrame){timestamp, targetTimestamp};
}

static inline double FlutterVSyncUpdatedRate(FlutterVSyncFrame f, double previous) {
  double duration = f.target - f.start;
  if (duration > 0.0) {
    double rounded = round(1.0 / duration);
    if (rounded > 0.0) return rounded;
  }
  return previous;
}
#endif
