#define _XOPEN_SOURCE 700
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ucontext.h>

typedef uint32_t u3 __attribute__((ext_vector_type(3)));
extern void imp_prefix_sum_test_compute_main(u3, const void *, void *);
extern void imp_compute_3d_test_compute_main(u3, u3, void *);
extern void imp_threadgroup_sizing_test_compute_main(u3, void *);
extern uint32_t *host_shared(void);

enum { N=1024, STACK=32768 };
static ucontext_t scheduler, co[N];
static unsigned char *stacks;
static uint32_t input[N+1], backup[N+1], output[N+2];
static unsigned current, phase[N], done[N];
static unsigned barrier_checks;
static uint32_t seed=0x4ca56f21;
static uint32_t prng(void) { seed ^= seed<<13; seed ^= seed>>17; seed ^= seed<<5; return seed; }

void host_barrier(uint32_t flags, uint32_t scope) {
    assert(flags==2 && scope==1);
    phase[current]++; barrier_checks++;
    assert(swapcontext(&co[current], &scheduler)==0);
}
static void worker(unsigned id) {
    assert(id==current);
    imp_prefix_sum_test_compute_main((u3){id,0,0}, input, output+1);
    done[id]=1;
}
static unsigned run_prefix(unsigned count, unsigned order) {
    assert(count<=N); size_t payload=count;
    input[0]=count;
    for(unsigned i=1;i<=N;i++) input[i]=(i%3==0)?0xffffffffu:prng();
    if(count==5) for(unsigned i=1;i<=5;i++)input[i]=i;
    memcpy(backup,input,sizeof input);
    for(unsigned i=0;i<N+2;i++)output[i]=0xd3adb33fu;
    uint32_t* shared=host_shared();
    for(unsigned i=0;i<N;i++)shared[i]=0xa1b2c3d4u;
    memset(phase,0,sizeof phase);memset(done,0,sizeof done);
    for(unsigned i=0;i<N;i++){
        assert(getcontext(&co[i])==0);
        co[i].uc_stack.ss_sp=stacks+(size_t)i*STACK;co[i].uc_stack.ss_size=STACK;
        co[i].uc_stack.ss_flags=0;co[i].uc_link=&scheduler;
        makecontext(&co[i],(void(*)(void))worker,1,i);
    }
    unsigned nr=0,nbarrier=0;
    while(1){
        unsigned active=0,finished=0,perm[N];
        for(unsigned i=0;i<N;i++)perm[i]=i;
        if(order==1) for(unsigned i=0;i<N;i++)perm[i]=N-1-i;
        else if(order==2)for(unsigned i=N-1;i>0;i--){unsigned j=prng()%(i+1),k=perm[i];perm[i]=perm[j];perm[j]=k;}
        for(unsigned k=0;k<N;k++){
            unsigned i=perm[k];assert(!done[i]);current=i;
            assert(swapcontext(&scheduler,&co[i])==0);
            if(done[i])finished++;else{assert(phase[i]==nr+1);active++;}
        }
        nr++;
        // Each iteration corresponds to one actual barrier rendezvous or final
        // return of every thread. Divergent barrier behavior cannot pass.
        assert(active==N||finished==N);
        if(finished==N)break;
        nbarrier++;
        assert(nr<64);
    }
    // source: initial barrier, 10 up-sweep, root reset, 10 down-sweep, final.
    assert(nbarrier==23);
    uint32_t running=0;
    for(unsigned i=0;i<payload;i++){running+=input[1+i];assert(output[1+i]==running);}
    assert(memcmp(backup,input,sizeof input)==0);
    assert(output[0]==0xd3adb33fu);
    for(unsigned i=count+1;i<N+2;i++)assert(output[i]==0xd3adb33fu);
    for(unsigned i=0;i<N;i++)assert(phase[i]==nbarrier&&done[i]);
    return count;
}
int main(void) {
    stacks=malloc((size_t)N*STACK);assert(stacks);
    unsigned count[]={0,1,5,17,512,1023,1024};
    unsigned values=0,cases=0;
    for(unsigned order=0;order<3;order++) for(unsigned i=0;i<sizeof count/sizeof count[0];i++) {
        values+=run_prefix(count[i],order);cases++;
    }
    assert(cases==21&&barrier_checks==cases*N*23);
    printf("PREFIX actual AIR-derived host code cases=%u values=%u guard/input checks=pass workgroup_barrier_arrivals=%u workgroup_size=1024 scheduling_orders=3\n",cases,values,barrier_checks);
    free(stacks);
    uint32_t a[2050];for(unsigned i=0;i<2050;i++)a[i]=0xabcdef12u;
    for(unsigned i=0;i<2048;i++) imp_threadgroup_sizing_test_compute_main((u3){i,0,0},a+1);
    assert(a[0]==0xabcdef12u&&a[2049]==0xabcdef12u);
    for(unsigned i=0;i<2048;i++)assert(a[i+1]==i);
    printf("THREADGROUP actual AIR-derived host code values=2048 guard_checks=2\n");
    unsigned grids[][3]={{3,2,1},{2,2,3}};
    for(unsigned t=0;t<2;t++){
        unsigned gx=grids[t][0],gy=grids[t][1],gz=grids[t][2];
        unsigned w=gx*2,h=gy*3,d=gz*4,num=w*h*d;assert(num<=2048);
        for(unsigned i=0;i<2050;i++)a[i]=0xabcdef12u;
        for(unsigned z=0;z<d;z++)for(unsigned y=0;y<h;y++)for(unsigned x=0;x<w;x++)
            imp_compute_3d_test_compute_main((u3){gx,gy,gz},(u3){x,y,z},a+1);
        for(unsigned i=0;i<num;i++)assert(a[i+1]==i);
        assert(a[0]==0xabcdef12u&&a[num+1]==0xabcdef12u);
        printf("COMPUTE3D actual AIR-derived host code groups=%ux%ux%u values=%u guard_checks=2\n",gx,gy,gz,num);
    }
    return 0;
}
