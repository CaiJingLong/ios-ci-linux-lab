// Original C ABI wrapper for the genuine upstream non-inline Matrix::operator+.
// Placement construction avoids a separate owning temporary, not stack protection.
#include <new>
#include "impeller/geometry/matrix.h"
extern "C" __attribute__((visibility("default"))) void impeller_matrix_add_probe(
    const impeller::Matrix* lhs,const impeller::Matrix* rhs,impeller::Matrix* output) {
  ::new (static_cast<void*>(output)) impeller::Matrix(*lhs + *rhs);
}
