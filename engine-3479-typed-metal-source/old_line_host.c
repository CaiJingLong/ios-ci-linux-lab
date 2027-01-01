#include <stdio.h>
#include <math.h>
#include <string.h>
#include <stdint.h>
extern void vertex_probe(const float*,const float*,float*);
extern void fragment_probe(const float*,const float*,const void*,const void*,float*);
float fmin_air(float a,float b) __asm__("air.fast_fmin.f32");float fmin_air(float a,float b){return fminf(a,b);}
float fmax_air(float a,float b) __asm__("air.fast_fmax.f32");float fmax_air(float a,float b){return fmaxf(a,b);}
float clamp_air(float a,float b,float c) __asm__("air.fast_clamp.f32");float clamp_air(float a,float b,float c){return fminf(fmaxf(a,b),c);}
float sqrt_air(float a) __asm__("air.fast_sqrt.f32");float sqrt_air(float a){return sqrtf(a);}
float abs_air(float a) __asm__("air.fast_fabs.f32");float abs_air(float a){return fabsf(a);}
static const void* expected_tex;static const void* expected_sampler;
static float expected_x[2];static int expected_n,calls,mask,bad,total_samples;
static float fixture(float x){return .2f+.7f*fminf(fmaxf(x,0.f),1.f);}
void sample_probe(const void* tex,const void* smp,float x,float y,int norm,int ox,int oy,int lod,float bias,int access,float*out){
  if(tex!=expected_tex||smp!=expected_sampler||fabsf(y)>1e-6f||norm!=1||ox||oy)bad++;
  int found=-1;for(int k=0;k<expected_n;k++)if(!(mask&(1<<k))&&fabsf(x-expected_x[k])<1e-5f){found=k;break;}
  if(found<0)bad++;else mask|=1<<found;
  calls++;total_samples++;out[0]=fixture(x);out[1]=.33f;out[2]=.71f;out[3]=1.f;
}
static float dot3(float x,float y,const float*e){return x*e[0]+y*e[1]+e[2];}
int main(){
  for(int k=0;k<128;k++){
    float in[14],copy[14],m[16],mc[16],out[20]={0},want[18];out[0]=12345;out[19]=6789;
    for(int i=0;i<14;i++)in[i]=((i*11+k*7)%47-23)*.125f;
    for(int i=0;i<16;i++)m[i]=((i*5+k*3)%37-18)*.0625f;
    memcpy(copy,in,sizeof in);memcpy(mc,m,sizeof m);memcpy(want,in,sizeof in);
    for(int i=0;i<4;i++)want[14+i]=m[i]*in[0]+m[4+i]*in[1]+m[12+i];
    vertex_probe(in,m,out+1);
    if(memcmp(copy,in,sizeof in)||memcmp(mc,m,sizeof m)||out[0]!=12345||out[19]!=6789)return 1;
    for(int i=0;i<18;i++)if(out[i+1]!=want[i]){fprintf(stderr,"vertex mismatch %d %d %g %g\n",k,i,out[i+1],want[i]);return 2;}
  }
  int tex=5,smp=6,branches=0;expected_tex=&tex;expected_sampler=&smp;double maxerr=0;
  for(int k=0;k<256;k++){
    float in[14],copy[14],buf[8]={.125f,.375f,.75f,.5f,0.f,17.f,19.f,23.f},bc[8],d[4],out[6]={12345,0,0,0,0,6789};
    float x=(k%9-4)*.125f,y=(k%7-3)*.125f;in[0]=x;in[1]=y;
    int branch=k%4;
    float target[]={.25f+(k%5)*.125f,.25f+(k%4)*.125f,.75f+(k%3)*.125f,.625f+(k%4)*.125f};
    if(branch==0)target[k%4]=-.125f;
    if(branch==2){target[1]=1.25f;target[3]=1.5f;}
    buf[4]=(branch==1||branch==2)?1.f:0.f;
    for(int e=0;e<4;e++){float*a=in+2+3*e;a[0]=(e+1)*.25f;a[1]=(e-1)*.125f;a[2]=target[e]-a[0]*x-a[1]*y;d[e]=dot3(x,y,a);}
    memcpy(copy,in,sizeof in);memcpy(bc,buf,sizeof buf);
    float a=fminf(d[0],d[2]),b=fminf(d[1],d[3]),alpha=0;
    expected_n=calls=mask=bad=0;
    if(d[0]<0||d[1]<0||d[2]<0||d[3]<0){branches|=1;}
    else if(buf[4]==1.f){
      expected_n=1;
      if(b<1.f){branches|=2;expected_x[0]=fminf(fmaxf(1.f-hypotf(a-1.f,b-1.f),0.f),1.f);}
      else{branches|=4;expected_x[0]=a;}
      alpha=fixture(expected_x[0]);
    }else{branches|=8;expected_n=2;expected_x[0]=a;expected_x[1]=b;alpha=fixture(a)*fixture(b);}
    fragment_probe(in,buf,&tex,&smp,out+1);
    if(calls!=expected_n||mask!=((1<<expected_n)-1)||bad||memcmp(copy,in,sizeof in)||memcmp(bc,buf,sizeof buf)||out[0]!=12345||out[5]!=6789){fprintf(stderr,"sample/guard mismatch k=%d calls=%d expected=%d bad=%d mask=%d\n",k,calls,expected_n,bad,mask);return 3;}
    float want[]={buf[0]*alpha,buf[1]*alpha,buf[2]*alpha,alpha};
    for(int i=0;i<4;i++){double er=fabsf(want[i]-out[i+1]);if(er>maxerr)maxerr=er;if(!isfinite(out[i+1])||er>1e-5f){fprintf(stderr,"frag mismatch %d/%d %g %g\n",k,i,want[i],out[i+1]);return 4;}}
  }
  if(branches!=15||total_samples!=256)return 5;
  printf("OLD_LINE_CPU vertex_cases=128 vertex_values=2304 fragment_cases=256 fragment_values=1024 guards=768 branchmask=%d controlled_sample_requests=%d max_error=%g\n",branches,total_samples,maxerr);
  return 0;
}
