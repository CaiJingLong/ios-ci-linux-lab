// Actual non-inline upstream Matrix::Invert, no device/runtime replacement.
#include "impeller/geometry/matrix.h"
extern "C" __attribute__((visibility("default"))) float impeller_geometry_probe(float x,float y,float z) {
  impeller::Matrix value(x,0,0,0, 0,y,0,0, 0,0,z,0, 1,2,3,1);
  const auto inverse=value.Invert();
  return inverse.m[0]+inverse.m[13];
}
