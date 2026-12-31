// Actual Modern linear-gradient runtime SSBO and native framebuffer input fixtures.
// Original pinned source: gradient_fill.vert 824f496ea8c2; linear_gradient_ssbo_fill.frag
// 00d5d5529fae; dithering.glsl 5494c4ecee45; framebuffer_blend.vert 928915f6688b;
// framebuffer_blend.frag 624bb7dc17d7, blend_select.glsl 57a18c63defb.
typedef struct {float color[4];float stop,inv;unsigned char pad[8];} V3ColorPoint;
typedef struct {float start[2],end[2],alpha,tile;unsigned char pad0[8];float decal[4];int length;unsigned char pad1[4];float direction[2],inverseDot;unsigned char pad2[12];} V3GradientFrag;
_Static_assert(sizeof(V3ColorPoint)==32 && __builtin_offsetof(V3ColorPoint,stop)==16 && __builtin_offsetof(V3ColorPoint,inv)==20,"actual ColorPoint ABI");
_Static_assert(sizeof(V3GradientFrag)==80 && __builtin_offsetof(V3GradientFrag,length)==48 && __builtin_offsetof(V3GradientFrag,direction)==56 && __builtin_offsetof(V3GradientFrag,inverseDot)==64,"actual modern FragInfo ABI");
static id<MTLRenderPipelineState> PairPipeline(id<MTLDevice> device,id<MTLFunction> v,id<MTLFunction> f,NSUInteger attrs,NSString *label,NSMutableString *report){
  if(!v||!f||[v functionType]!=1||[f functionType]!=2){[report appendFormat:@"[FAIL] %@ exact stage pair unavailable.\n",label];return nil;}
  MTLVertexDescriptor *layout=[MTLVertexDescriptor vertexDescriptor];
  for(NSUInteger i=0;i<attrs;i++){MTLVertexAttributeDescriptor *a=[[layout attributes] objectAtIndexedSubscript:i];[a setFormat:29];[a setOffset:i*8];[a setBufferIndex:30];}
  MTLVertexBufferLayoutDescriptor *b=[[layout layouts] objectAtIndexedSubscript:30];[b setStride:attrs*8];[b setStepFunction:1];[b setStepRate:1];
  MTLRenderPipelineDescriptor *d=[[MTLRenderPipelineDescriptor alloc] init];[d setVertexFunction:v];[d setFragmentFunction:f];[d setVertexDescriptor:layout];
  MTLRenderPipelineColorAttachmentDescriptor *c=[[d colorAttachments] objectAtIndexedSubscript:0];[c setPixelFormat:70];[c setWriteMask:15];
  NSError *err=nil;id<MTLRenderPipelineState> p=[device newRenderPipelineStateWithDescriptor:d error:&err];
  [report appendFormat:@"[%@] %@ actual GPU pipeline: %@\n",p?@"PASS":@"FAIL",label,ErrorText(err)];[d release];return p;
}
static id<MTLTexture> V3Target(id<MTLDevice> device,NSUInteger w,NSUInteger h){
 MTLTextureDescriptor *d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:70 width:w height:h mipmapped:0];[d setStorageMode:0];[d setUsage:4];return [device newTextureWithDescriptor:d];
}
static unsigned char UNorm(float f){
 if(f<0)f=0;if(f>1)f=1;return (unsigned char)(f*255.f+.5f);
}
static unsigned int Bayer(unsigned int x,unsigned int y){
 x%=8;y^=x;return ((y&1)<<5)|((x&1)<<4)|((y&2)<<2)|((x&2)<<1)|((y&4)>>1)|((x&4)>>2);
}
static BOOL GradientDraw(id<MTLDevice> device,id<MTLRenderPipelineState> pipeline,BOOL swap,NSMutableString *report){
 enum {W=16,H=16,N=W*H*4,G=32,COLORS=513};
 const float vertices[12]={-.5,-.5,.5,-.5,-.5,.5,-.5,.5,.5,-.5,.5,.5};
 const float frame[32]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1, .5,0,0,0,0,1,0,0,0,0,1,0,.625f+1.f/1024.f,0,0,1};
 const V3GradientFrag info={.start={0,0},.end={1,0},.alpha=1,.tile=0,.decal={0,0,0,0},.length=COLORS,.direction={1,0},.inverseDot=1};
 V3ColorPoint colors[COLORS];
 for(NSUInteger i=0;i<COLORS;i++){
   colors[i].color[0]=(float)(17+(i*7)%83)/128.f;colors[i].color[1]=(float)(13+(i*11)%89)/128.f;colors[i].color[2]=(float)(19+(i*13)%79)/128.f;colors[i].color[3]=1;
   if(swap){float v=colors[i].color[0];colors[i].color[0]=colors[i].color[2];colors[i].color[2]=v;}
   colors[i].stop=(float)i/512.f;colors[i].inv=i?512.f:0;
   for(NSUInteger k=0;k<8;k++)colors[i].pad[k]=0xA7;
 }
 id<MTLBuffer> v=MakeInput(device,vertices,sizeof(vertices)),u=MakeInput(device,frame,sizeof(frame)),f=MakeInput(device,&info,sizeof(info)),c=MakeInput(device,colors,sizeof(colors));
 id<MTLTexture> dst=V3Target(device,W,H);id<MTLCommandQueue> q=[device newCommandQueue];BOOL ok=0;
 if(!pipeline||!v||!u||!f||!c||!dst||!q){[report appendFormat:@"[FAIL] Modern 513 SSBO resource allocation\n"];goto cleanup;}
 MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];MTLRenderPassColorAttachmentDescriptor *ca=[[pass colorAttachments] objectAtIndexedSubscript:0];
 [ca setTexture:dst];[ca setLoadAction:2];[ca setStoreAction:1];[ca setClearColor:(MTLClearColor){0,0,0,0}];
 id<MTLCommandBuffer> cmd=[q commandBuffer];id<MTLRenderCommandEncoder> enc=[cmd renderCommandEncoderWithDescriptor:pass];if(!enc)goto cleanup;
 [enc setRenderPipelineState:pipeline];[enc setVertexBuffer:u offset:0 atIndex:0];[enc setVertexBuffer:v offset:0 atIndex:30];[enc setFragmentBuffer:f offset:0 atIndex:0];[enc setFragmentBuffer:c offset:0 atIndex:1];[enc drawPrimitives:3 vertexStart:0 vertexCount:6];
 [enc endEncoding];[cmd commit];[cmd waitUntilCompleted];
 if([cmd status]!=4){[report appendFormat:@"[FAIL] Modern 513 SSBO GPU completion %lu %@\n",[cmd status],ErrorText([cmd error])];goto cleanup;}
 unsigned char pixels[N+G];for(NSUInteger i=0;i<sizeof(pixels);i++)pixels[i]=0xA5;
 [dst getBytes:pixels bytesPerRow:W*4 fromRegion:(MTLRegion){{0,0,0},{W,H,1}} mipmapLevel:0];
 NSUInteger passed=0,guards=0,maxindex=0,maxerror=0;uint64_t ditherMask=0;
 for(NSUInteger y=0;y<H;y++)for(NSUInteger x=0;x<W;x++){
   unsigned char wanted[4]={0,0,0,0};BOOL inside=x>=4&&x<12&&y>=4&&y<12;
   if(inside){
     float t=.625f+1.f/1024.f+.5f*(2.f*((float)x+.5f)/(float)W-1.f);
     unsigned int i=(unsigned int)(t*512.f);float ratio=(t-colors[i].stop)*512.f;if((NSUInteger)i+1>maxindex)maxindex=i+1;
     unsigned int m=Bayer((unsigned int)x,(unsigned int)y);ditherMask|=((uint64_t)1<<m);float noise=((float)m/64.f-.4921875f)/64.f;
     for(NSUInteger k=0;k<3;k++)wanted[k]=UNorm(colors[i].color[k]+(colors[i+1].color[k]-colors[i].color[k])*ratio+noise);wanted[3]=255;
   }
   BOOL match=1;for(NSUInteger k=0;k<4;k++){int delta=(int)pixels[(y*W+x)*4+k]-(int)wanted[k];if(delta<0)delta=-delta;if((NSUInteger)delta>maxerror)maxerror=delta;if(delta>(inside&&k<3?1:0))match=0;}
   if(match)passed++;
 }
 for(NSUInteger i=N;i<N+G;i++)if(pixels[i]==0xA5)guards++;
 BOOL inputs=InputIntact(v,vertices,sizeof(vertices))&&InputIntact(u,frame,sizeof(frame))&&InputIntact(f,&info,sizeof(info))&&InputIntact(c,colors,sizeof(colors));
 ok=passed==W*H&&guards==G&&inputs&&maxindex>256&&ditherMask==(uint64_t)-1;
 [report appendFormat:@"[%@] Modern actual 513-color SSBO buffer1, swap=%@, %lu/256 pixels (RGB ±1 unorm, alpha/exterior exact), max error=%lu, CPU expected max index=%lu, Bayer64=%@, guards=%lu/32, inputs %@, GPU status=%lu. Only linear gradient.\n",ok?@"PASS":@"FAIL",swap?@"yes":@"no",passed,maxerror,maxindex,ditherMask==(uint64_t)-1?@"yes":@"no",guards,inputs?@"intact":@"changed",[cmd status]];
cleanup:
 [(id)v release];[(id)u release];[(id)f release];[(id)c release];[(id)dst release];[(id)q release];return ok;
}
static BOOL ModernGate(id<MTLDevice> device,id<MTLLibrary> entity,id<MTLLibrary> modern,NSMutableString *report){
 [report appendFormat:@"\n=== Actual Modern linear gradient runtime storage buffer ===\n"];
 if(!entity||!modern){[report appendFormat:@"[NOT RUN] Required full Entity or Modern library unavailable.\n"];return 0;}
 id<MTLFunction> v=[entity newFunctionWithName:@"imp_gradient_fill_vertex_main"],f=[modern newFunctionWithName:@"imp_linear_gradient_ssbo_fill_fragment_main"];
 id<MTLRenderPipelineState> pipe=PairPipeline(device,v,f,1,@"Gradient stock vertex + actual Modern SSBO fragment",report);
 BOOL a=pipe&&GradientDraw(device,pipe,0,report);BOOL b=pipe&&GradientDraw(device,pipe,1,report);[(id)pipe release];[(id)v release];[(id)f release];
 [report appendFormat:@"[%@] Modern actual linear SSBO two complementary array cases %u/2; four other Modern entries metadata only.\n",a&&b?@"PASS":@"FAIL",(unsigned int)a+(unsigned int)b];return a&&b;
}
static BOOL FramebufferDraw(id<MTLDevice> device,id<MTLRenderPipelineState> pipeline,int mode,NSUInteger destination,NSMutableString *report){
 enum {W=16,H=16,N=W*H*4,G=32};
 // Native source FB vertex attr0=position, attr1=UV.
 const float vertices[24]={-.5,-.5,.5,.5, .5,-.5,.5,.5, -.5,.5,.5,.5, -.5,.5,.5,.5, .5,-.5,.5,.5, .5,.5,.5,.5};
 const float frame[16]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};const unsigned short frag[2]={0x3c00,0x3c00}; // half src/dst alpha=1, size4
 const unsigned char texels[16]={255,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255};
 const unsigned char clears[3][4]={{0,255,0,255},{0,0,255,255},{255,255,255,255}};
 const unsigned char *clear=clears[destination];unsigned char want[4];for(NSUInteger i=0;i<4;i++)want[i]=clear[i];
 // Screen with opaque red sets R=1, preserves destination G,B; multiply preserves destination R, zeros G,B.
 if(mode==10){want[1]=0;want[2]=0;}else want[0]=255;
 id<MTLBuffer> v=MakeInput(device,vertices,sizeof(vertices)),u=MakeInput(device,frame,sizeof(frame)),f=MakeInput(device,frag,sizeof(frag));
 id<MTLTexture> dst=V3Target(device,W,H);MTLTextureDescriptor *sd=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:70 width:2 height:2 mipmapped:0];[sd setStorageMode:0];[sd setUsage:1];id<V3Texture> src=(id<V3Texture>)[device newTextureWithDescriptor:sd];
 MTLSamplerDescriptor *samplerDesc=[[MTLSamplerDescriptor alloc] init];[samplerDesc setMinFilter:0];[samplerDesc setMagFilter:0];[samplerDesc setSAddressMode:0];[samplerDesc setTAddressMode:0];[samplerDesc setNormalizedCoordinates:1];
 id<MTLSamplerState> sampler=[(id<V3Device>)device newSamplerStateWithDescriptor:samplerDesc];[samplerDesc release];id<MTLCommandQueue> q=[device newCommandQueue];BOOL ok=0;
 if(!pipeline||!v||!u||!f||!src||!dst||!sampler||!q){[report appendFormat:@"[FAIL] Framebuffer resources\n"];goto cleanup;}
 [src replaceRegion:(MTLRegion){{0,0,0},{2,2,1}} mipmapLevel:0 withBytes:texels bytesPerRow:8];
 MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];MTLRenderPassColorAttachmentDescriptor *ca=[[pass colorAttachments] objectAtIndexedSubscript:0];
 [ca setTexture:dst];[ca setLoadAction:2];[ca setStoreAction:1];[ca setClearColor:(MTLClearColor){clear[0]/255.,clear[1]/255.,clear[2]/255.,1}];
 id<MTLCommandBuffer> cmd=[q commandBuffer];id<V3Encoder> enc=(id<V3Encoder>)[cmd renderCommandEncoderWithDescriptor:pass];if(!enc)goto cleanup;
 [enc setRenderPipelineState:pipeline];[enc setVertexBuffer:u offset:0 atIndex:0];[enc setVertexBuffer:v offset:0 atIndex:30];[enc setFragmentBuffer:f offset:0 atIndex:0];[enc setFragmentTexture:src atIndex:0];[enc setFragmentSamplerState:sampler atIndex:0];
 [enc drawPrimitives:3 vertexStart:0 vertexCount:6];[enc endEncoding];[cmd commit];[cmd waitUntilCompleted];
 if([cmd status]!=4){[report appendFormat:@"[FAIL] Framebuffer completion status %lu %@\n",[cmd status],ErrorText([cmd error])];goto cleanup;}
 unsigned char pixels[N+G];for(NSUInteger i=0;i<sizeof(pixels);i++)pixels[i]=0xA5;
 [dst getBytes:pixels bytesPerRow:W*4 fromRegion:(MTLRegion){{0,0,0},{W,H,1}} mipmapLevel:0];
 NSUInteger good=0,guards=0;for(NSUInteger y=0;y<H;y++)for(NSUInteger x=0;x<W;x++){
   const unsigned char *expected=(x>=4&&x<12&&y>=4&&y<12)?want:clear;BOOL match=1;
   for(NSUInteger k=0;k<4;k++)if(pixels[(y*W+x)*4+k]!=expected[k])match=0;if(match)good++;
 }
 for(NSUInteger i=N;i<N+G;i++)if(pixels[i]==0xA5)guards++;
 unsigned char texelReadback[16];[src getBytes:texelReadback bytesPerRow:8 fromRegion:(MTLRegion){{0,0,0},{2,2,1}} mipmapLevel:0];BOOL input=1;for(NSUInteger i=0;i<16;i++)if(texelReadback[i]!=texels[i])input=0;
 input=input&&InputIntact(v,vertices,sizeof(vertices))&&InputIntact(u,frame,sizeof(frame))&&InputIntact(f,frag,sizeof(frag));ok=good==W*H&&guards==G&&input;
 NSUInteger c=(8*W+8)*4;
 [report appendFormat:@"[%@] Actual single-sample framebuffer color0 fetch, blend=%d dest=(%u,%u,%u), source red; center expected (%u,%u,%u,%u) observed (%u,%u,%u,%u), %lu/256 exact pixels, %lu/32 guards, inputs %@, completion=%lu.\n",ok?@"PASS":@"FAIL",mode,clear[0],clear[1],clear[2],want[0],want[1],want[2],want[3],pixels[c],pixels[c+1],pixels[c+2],pixels[c+3],good,guards,input?@"intact":@"changed",[cmd status]];
cleanup:
 [(id)v release];[(id)u release];[(id)f release];[(id)src release];[(id)dst release];[(id)sampler release];[(id)q release];return ok;
}
static BOOL FramebufferGate(id<MTLDevice> device,id<MTLLibrary> fb,NSMutableString *report){
 [report appendFormat:@"\n=== Actual Framebuffer input-color and optional blend constants ===\n"];
 if(!fb){[report appendFormat:@"[NOT RUN] Full Framebuffer group unavailable.\n"];return 0;}
 id<MTLFunction> v=[fb newFunctionWithName:@"imp_framebuffer_blend_vertex_main"];
 const int modes[]={-1,0,10,0};NSUInteger passed=0,total=0;
 for(NSUInteger i=0;i<4;i++){
   MTLFunctionConstantValues *values=[[MTLFunctionConstantValues alloc] init];float mode=(float)modes[i],decal=1;
   if(modes[i]>=0){[values setConstantValue:&mode type:3 atIndex:0];[values setConstantValue:&decal type:3 atIndex:1];}
   NSError *err=nil;id<MTLFunction> f=[(id<V3Library>)fb newFunctionWithName:@"imp_framebuffer_blend_fragment_main" constantValues:values error:&err];[values release];
   [report appendFormat:@"[%@] FB fresh specialization slot0=%d, slot1=%@, %@\n",f?@"PASS":@"FAIL",modes[i],modes[i]<0?@"default 1":@"explicit 1",ErrorText(err)];
   id<MTLRenderPipelineState> pipe=PairPipeline(device,v,f,2,@"Actual FB native input-color pipeline (single sample)",report);
   for(NSUInteger dest=0;dest<3;dest++){if(pipe&&FramebufferDraw(device,pipe,modes[i],dest,report))passed++;total++;}
   [(id)pipe release];[(id)f release];
 }
 [(id)v release];[report appendFormat:@"[%@] FB real color attachment read, 4 fresh pipelines × 3 destination colors = %lu/%lu. NOT all blend modes, NOT MSAA subpass or decal-outside acceptance.\n",passed==total?@"PASS":@"FAIL",passed,total];return passed==total;
}
