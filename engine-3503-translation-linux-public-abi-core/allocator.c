// Independent LP64 Swift ABI storage helper. No platform SDK headers.
typedef __UINT64_TYPE__ u64;
typedef __UINT32_TYPE__ u32;
typedef __SIZE_TYPE__ size_t;
extern int posix_memalign(void **,size_t,size_t);
extern void free(void *);
extern void abort(void) __attribute__((noreturn));
static __attribute__((noinline)) void demand(int c) {if(!c)abort();}
void lab_translation_check_pointer(const void *p) {demand(p!=0);}
void lab_translation_check_metadata(const void *p,u64 state) {demand(p!=0 && state==0);}
const unsigned char *lab_translation_vwt(const void *meta) {
    demand(meta!=0);
    const unsigned char *w=((const unsigned char *const *)meta)[-1];
    demand(w!=0);return w;
}
void *lab_translation_alloc(const void *meta,u64 exact_size,u64 min_size,u64 expected_stride,u64 expected_align) {
    const unsigned char *w=lab_translation_vwt(meta);
    u64 size=*(const u64 *)(w+64), stride=*(const u64 *)(w+72);
    u32 flags=*(const u32 *)(w+80);
    size_t align=(flags&0xffu)+1u;
    demand(!(flags&0x00400000u)); // Complete actual provider VWT.
    demand(size<=stride && stride<=0x1000000 && size>=min_size);
    demand(!exact_size || size==exact_size);
    demand(!expected_stride || stride==expected_stride);
    demand(!expected_align || align==expected_align);
    if(align<sizeof(void*))align=sizeof(void*);
    demand(align && !(align&(align-1)) && align<=4096);
    void *v=0;demand(posix_memalign(&v,align,stride?stride:align)==0 && v!=0);
    return v;
}
void lab_translation_check_enum(const void *meta) {
    const unsigned char *w=lab_translation_vwt(meta);
    demand((*(const u32 *)(w+80)&0x00200000u)!=0); // actual HasEnumWitnesses
}
