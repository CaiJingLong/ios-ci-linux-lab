from pathlib import Path
import random
rng=random.Random(0x951220)
lo=-(1<<127);hi=(1<<127)-1
cases=[(a,b) for a in (lo,lo+1,-(1<<64),-1,0,1,1<<64,hi) for b in (lo,-(1<<64),-7,-1,1,7,1<<64,hi) if not (a==lo and b==-1)]
for _ in range(4096):
    a=rng.randint(lo,hi);b=rng.randint(1,1<<rng.choice([1,32,63,64,65,96,126]))
    if rng.randrange(2): b=-b
    cases.append((a,b))
def expr(v):
    u=v%(1<<128)
    return f"(I)(((U)0x{u>>64:016x}ULL<<64)|(U)0x{u&((1<<64)-1):016x}ULL)"
preamble=r'''
#include <stdio.h>
typedef __int128 I;
typedef unsigned __int128 U;
extern I __divti3(I,I);
static const struct { I a,b,q; } cases[]={
'''
body="\n".join("{"+",".join(map(expr,(a,b,(-1 if (a<0)!=(b<0) else 1)*(abs(a)//abs(b)))))+"}," for a,b in cases)
post=r'''
};
int main(void) {
  for (unsigned i=0;i<sizeof(cases)/sizeof(cases[0]);i++) {
    if (__divti3(cases[i].a,cases[i].b)!=cases[i].q) {
      fprintf(stderr,"FAIL signed case %u\n",i);return 1;
    }
  }
  printf("SIGNED_COMPILER_RT_HOST_SEMANTIC_PASS %zu cases\n",sizeof(cases)/sizeof(cases[0]));
  return 0;
}
'''
Path("test_signed.c").write_text(preamble+body+post)
