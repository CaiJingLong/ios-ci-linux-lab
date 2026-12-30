import random
from pathlib import Path
rnd=random.Random(0x951220)
cases=[]
max128=(1<<128)-1
for a in [0,1,2,(1<<32)-1,1<<32,(1<<64)-1,1<<64,(1<<127),max128]:
    for b in [1,2,(1<<32)-1,1<<32,(1<<64)-1,1<<64,(1<<127),max128]:
        cases.append((a,b))
for _ in range(4096):
    a=rnd.getrandbits(128)
    b=rnd.getrandbits(rnd.choice([1,32,63,64,65,96,127,128])) or 1
    cases.append((a,b))
def expr(v): return f"(((U)0x{v>>64:016x}ULL<<64)|(U)0x{v&((1<<64)-1):016x}ULL)"
header=r'''
#include <stdio.h>
#include <stdlib.h>
typedef unsigned __int128 U;
extern U __udivti3(U,U);
extern U __umodti3(U,U);
extern U __udivmodti4(U,U,U*);
static const struct { U a,b,q,r; } cases[] = {
'''
body="\n".join("{"+",".join(map(expr,(a,b,*divmod(a,b))))+"}," for a,b in cases)
footer=r'''
};
int main(void) {
  for (unsigned i=0; i<sizeof(cases)/sizeof(cases[0]); i++) {
    U a=cases[i].a,b=cases[i].b,r=0;
    if (__udivti3(a,b)!=cases[i].q || __umodti3(a,b)!=cases[i].r ||
        __udivmodti4(a,b,&r)!=cases[i].q || r!=cases[i].r ||
        __udivmodti4(a,b,0)!=cases[i].q) {
      fprintf(stderr,"FAIL case %u\n",i); return 1;
    }
  }
  printf("COMPILER_RT_DIVISION_HOST_SEMANTIC_PASS %zu cases\n",sizeof(cases)/sizeof(cases[0]));
  return 0;
}
'''
Path("test_division.c").write_text(header+body+footer)
