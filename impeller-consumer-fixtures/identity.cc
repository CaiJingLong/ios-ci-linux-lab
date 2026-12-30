// Minimal actual upstream Impeller identity call; no synthetic implementation.
#include "impeller/base/comparable.h"
extern "C" __attribute__((visibility("default"))) size_t impeller_identity_probe() {
  impeller::UniqueID a;
  impeller::UniqueID b;
  return b.id-a.id;
}
