// Native ARM Linux host harness using actual pinned Matrix header.
// This is a raw isolated machine-code test, not Mach-O or iOS process execution.
#include <cerrno>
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
int main(int argc,char**argv) {
  if(argc!=3)return 2;
  std::ifstream f(argv[1],std::ios::binary);
  std::vector<char> code((std::istreambuf_iterator<char>(f)),{});
  const auto entry=std::strtoull(argv[2],nullptr,10);
  if(code.empty() || entry>=code.size() || entry%4)return 3;
  void* mem=mmap(nullptr,code.size(),PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
  if(mem==MAP_FAILED)return 4;
  std::memcpy(mem,code.data(),code.size());
  if(mprotect(mem,code.size(),PROT_READ|PROT_EXEC))return 5;
  __builtin___clear_cache(static_cast<char*>(mem),static_cast<char*>(mem)+code.size());
  auto call=reinterpret_cast<Fn>(static_cast<char*>(mem)+entry);
  unsigned comparisons=0;
  for(int n=0;n<256;++n) {
    float aa[16],bb[16];
    for(int i=0;i<16;++i) { aa[i]=float((n*17+i*31)%4096-2048)/4.0f;bb[i]=float((n*23+i*7)%2048-1024)/8.0f; }
    Matrix a(aa[0],aa[1],aa[2],aa[3],aa[4],aa[5],aa[6],aa[7],aa[8],aa[9],aa[10],aa[11],aa[12],aa[13],aa[14],aa[15]);
    Matrix b(bb[0],bb[1],bb[2],bb[3],bb[4],bb[5],bb[6],bb[7],bb[8],bb[9],bb[10],bb[11],bb[12],bb[13],bb[14],bb[15]);
    Matrix out;
    call(&a,&b,&out);
    for(int i=0;i<16;++i) {
      if(out.m[i]!=aa[i]+bb[i] || a.m[i]!=aa[i] || b.m[i]!=bb[i]) {
        std::fprintf(stderr,"Mismatch case %d item %d\n",n,i);return 6;
      }
      ++comparisons;
    }
  }
  munmap(mem,code.size());
  std::printf("ACTUAL_EXTRACTED_ARM64_MATRIX_ADD_PASS %u CASES 256\n",comparisons);
  return 0;
}
