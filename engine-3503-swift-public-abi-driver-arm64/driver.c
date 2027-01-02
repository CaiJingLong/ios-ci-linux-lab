// Self-owned C helper. No Swift interface/module is imported in this client.
// These VWT offsets follow open Swift ABI ValueWitness.def (LP64).
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#include <string.h>
static uint64_t callbacks;
void *lab_allocate(const void *metadata) {
    assert(metadata);
    const unsigned char *witness = ((const unsigned char * const *)metadata)[-1];
    assert(witness);
    uint64_t size=0,stride=0; uint32_t flags=0;
    memcpy(&size,witness+64,8); memcpy(&stride,witness+72,8); memcpy(&flags,witness+80,4);
    size_t align=(flags & 0xFFu)+1u;
    if (align<sizeof(void*))align=sizeof(void*);
    assert(align && !(align&(align-1)) && align<=4096 && size<=stride && stride<=65536);
    void *v=NULL;
    assert(posix_memalign(&v,align,stride?stride:align)==0 && v);
    printf("ACTUAL_VWT_SIZE=%llu STRIDE=%llu ALIGN=%zu\n",(unsigned long long)size,(unsigned long long)stride,align);
    fflush(stdout);
    return v;
}
uint64_t lab_callback(uint64_t input) {callbacks++;return input*2+3;}
int lab_verify(uint64_t value,uint64_t lifecycle) {
    if(value!=85 || callbacks!=1 || lifecycle!=101) {
        fprintf(stderr,"VALUE=%llu CALLBACK=%llu LIFECYCLE=%llu\n",(unsigned long long)value,(unsigned long long)callbacks,(unsigned long long)lifecycle);
        return 1;
    }
    puts("ABI_ONLY_VALUE=85 CALLBACK=1 CREATED=1 DESTROYED=1"); return 0;
}

void lab_check_witness(const void *compilerSeed,const void *querySeed,const void *queryLayer,
                       const void *symbolicHost,const void *canonicalHost,uint64_t state) {
    assert(compilerSeed && querySeed && queryLayer && symbolicHost && canonicalHost);
    assert(compilerSeed == querySeed);
    assert(symbolicHost == canonicalHost && state==0);
    puts("ACTUAL_SEED_WITNESS_EQUAL=1 NESTED_LAYER_WITNESS_NONNULL=1 CANONICAL_HOST_METADATA_EQUAL=1");
    fflush(stdout);
}
