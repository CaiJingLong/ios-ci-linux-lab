// Native ARM Linux only. Call the exact audited 52-byte pure math C ABI code.
// The genuine Flutter Matrix header defines the actual object representation.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <type_traits>
#include <vector>
#include <sys/mman.h>
#include "impeller/geometry/matrix.h"
using impeller::Matrix;
using Fn=void(*)(const Matrix*,const Matrix*,Matrix*);
static_assert(sizeof(Matrix)==64);
static_assert(std::is_trivially_copyable_v<Matrix>);
struct alignas(64) GuardedMatrix {
  std::array<unsigned char,64> before;
  alignas(64) Matrix value;
  std::array<unsigned char,64> after;
  explicit GuardedMatrix(const Matrix& m):value(m) {before.fill(0xa5);after.fill(0x5a);}
  bool intact()const {return std::all_of(before.begin(),before.end(),[](unsigned char x){return x==0xa5;}) &&
     std::all_of(after.begin(),after.end(),[](unsigned char x){return x==0x5a;});}
};
int main(int argc,char**argv) {
  if(argc!=3)return 2;
  std::ifstream f(argv[1],std::ios::binary);
  std::vector<char> code((std::istreambuf_iterator<char>(f)),{});
  const auto entry=std::strtoull(argv[2],nullptr,10);
  if(code.size()!=52 || entry!=0)return 3;
  void* mem=mmap(nullptr,code.size(),PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
  if(mem==MAP_FAILED)return 4;
  std::memcpy(mem,code.data(),code.size());
  if(mprotect(mem,code.size(),PROT_READ|PROT_EXEC))return 5;
  __builtin___clear_cache(static_cast<char*>(mem),static_cast<char*>(mem)+code.size());
  auto call=reinterpret_cast<Fn>(static_cast<char*>(mem)+entry);
  unsigned comparisons=0;
  for(int n=0;n<256;++n) {
    float aa[16],bb[16];
    for(int i=0;i<16;++i) {aa[i]=float((n*17+i*31)%4096-2048)/4.0f;bb[i]=float((n*23+i*7)%2048-1024)/8.0f;}
    GuardedMatrix a(Matrix(aa[0],aa[1],aa[2],aa[3],aa[4],aa[5],aa[6],aa[7],aa[8],aa[9],aa[10],aa[11],aa[12],aa[13],aa[14],aa[15]));
    GuardedMatrix b(Matrix(bb[0],bb[1],bb[2],bb[3],bb[4],bb[5],bb[6],bb[7],bb[8],bb[9],bb[10],bb[11],bb[12],bb[13],bb[14],bb[15]));
    GuardedMatrix out{Matrix()};
    auto x=reinterpret_cast<uintptr_t>(&a.value),y=reinterpret_cast<uintptr_t>(&b.value),z=reinterpret_cast<uintptr_t>(&out.value);
    auto apart=[](uintptr_t p,uintptr_t q){return p+64<=q || q+64<=p;};
    if((x|y|z)&63u || !apart(x,y)||!apart(x,z)||!apart(y,z))return 7;
    call(&a.value,&b.value,&out.value);
    if(!a.intact()||!b.intact()||!out.intact())return 8;
    for(int i=0;i<16;++i) {
      if(out.value.m[i]!=aa[i]+bb[i]||a.value.m[i]!=aa[i]||b.value.m[i]!=bb[i]) {
        std::fprintf(stderr,"Mismatch case %d item %d\n",n,i);return 6;
      }
      ++comparisons;
    }
  }
  munmap(mem,code.size());
  std::printf("ACTUAL_EXTRACTED_ARM64_MATRIX_ADD_PASS %u CASES 256; ALIGNED_NONOVERLAP_GUARDS_INPUTS_INTACT\n",comparisons);
  return 0;
}
