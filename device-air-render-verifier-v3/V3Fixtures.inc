// v3 device-only source-generated group inventory and actual Glyph specialization.
// Uses public Metal/Foundation ABI declarations; no SDK engagement or provider substitutes.
@class MTLFunctionConstantValues, MTLSamplerDescriptor;
@interface MTLFunctionConstantValues : NSObject
- (void)setConstantValue:(const void *)value type:(NSUInteger)type atIndex:(NSUInteger)index;
@end
@interface NSDictionary (V3Count)
- (NSUInteger)count;
@end
@interface MTLFunctionConstant : NSObject
- (NSString *)name;
- (NSUInteger)type;
- (NSUInteger)index;
- (BOOL)required;
@end
@protocol V3Function <MTLFunction>
- (NSDictionary *)functionConstantsDictionary;
@end
@protocol V3Library <MTLLibrary>
- (id<MTLFunction>)newFunctionWithName:(NSString *)name constantValues:(MTLFunctionConstantValues *)values error:(NSError **)error;
@end
@protocol MTLSamplerState
@end
@interface MTLSamplerDescriptor : NSObject
- (void)setMinFilter:(NSUInteger)filter;
- (void)setMagFilter:(NSUInteger)filter;
- (void)setSAddressMode:(NSUInteger)mode;
- (void)setTAddressMode:(NSUInteger)mode;
- (void)setNormalizedCoordinates:(BOOL)normalized;
@end
@protocol V3Texture <MTLTexture>
- (void)replaceRegion:(MTLRegion)region mipmapLevel:(NSUInteger)level withBytes:(const void *)bytes bytesPerRow:(NSUInteger)row;
@end
@protocol V3Encoder <MTLRenderCommandEncoder>
- (void)setFragmentTexture:(id<MTLTexture>)texture atIndex:(NSUInteger)index;
- (void)setFragmentSamplerState:(id<MTLSamplerState>)sampler atIndex:(NSUInteger)index;
@end
@protocol V3Device <MTLDevice>
- (id<MTLSamplerState>)newSamplerStateWithDescriptor:(MTLSamplerDescriptor *)descriptor;
@end
// Read-only dlsym probes. Exact Darwin public dlfcn ABI for arm64.
typedef struct {const char *dli_fname;void *dli_fbase;const char *dli_sname;void *dli_saddr;} V3DlInfo;
extern void *dlopen(const char *path,int mode);
extern void *dlsym(void *handle,const char *name);
extern char *dlerror(void);
extern int dladdr(const void *addr,V3DlInfo *info);
extern int dlclose(void *handle);
extern int strcmp(const char *,const char *);
extern char *strstr(const char *,const char *);
@interface NSString (V3Version)
- (NSInteger)integerValue;
@end
static void AuditAccessibility(NSMutableString *report) {
  const char *path="/System/Library/Frameworks/Accessibility.framework/Accessibility";
  const char *names[]={"AXAnimatedImagesEnabled","AXPrefersNonBlinkingTextInsertionIndicator","AXAnimatedImagesEnabledDidChangeNotification","AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification"};
  const unsigned int min[]={17,18,17,18};NSInteger major=[[[UIDevice currentDevice] systemVersion] integerValue];
  (void)dlerror();void *handle=dlopen(path,1|4);const char *err=dlerror(); // RTLD_LAZY|RTLD_LOCAL, Darwin
  [report appendFormat:@"\nAccessibility read-only provider probe (OS major=%ld): handle=%@ path=%s error=%s\n",major,handle?@"opened":@"unavailable",path,err?err:"none"];
  for(unsigned int i=0;i<4;i++) {
    if(!handle||major<min[i]){[report appendFormat:@"[NOT RUN] %s: %@\n",names[i],!handle?@"framework handle unavailable":@"public API unavailable on this OS"];continue;}
    (void)dlerror();void *p=dlsym(handle,names[i]);const char *e=dlerror();V3DlInfo info={0};int traced=p?dladdr(p,&info):0;
    // The current actual named framework must own the found symbol; no alternate provider fallback.
    BOOL owned=traced && info.dli_fname && (strcmp(info.dli_fname,path)==0 || strstr(info.dli_fname,"/Accessibility.framework/Versions/")!=0);
    [report appendFormat:@"[%@] %s found=%@ symbol=%s provider=%s dlerror=%s\n",p&&!e&&owned?@"FOUND/OWNED":@"NOT CONFIRMED",names[i],p?@"yes":@"no",info.dli_sname?info.dli_sname:"unknown",info.dli_fname?info.dli_fname:"unknown",e?e:"none"];
    // An exact documented BOOL function is safe to invoke read-only. Notifications are data
    // addresses: never dereference or fabricate values. FALSE is a legitimate setting.
    if(i<2 && p && !e && owned){BOOL (*f)(void)=(BOOL(*)(void))p;BOOL value=f();[report appendFormat:@"[RETURNED] %s = %@ (setting, not a pass/fail)\n",names[i],value?@"true":@"false"];}
    else [report appendFormat:@"[NO INVOCATION] %s %@\n",names[i],i>=2?@"data existence only":@"provider not confirmed"];
  }
  if(handle)dlclose(handle);
}
static id<MTLLibrary> AuditFullGroup(id<MTLDevice> device,NSString *root,NSString *group,NSString *manifestName,NSUInteger expectedCount,BOOL *inventoryPassed,NSMutableString *report,UITextView *view){
  *inventoryPassed=0;
  NSString *p=[[NSBundle mainBundle] pathForResource:manifestName ofType:@"plist"];
  NSArray *rows=p?[NSArray arrayWithContentsOfFile:p]:nil;
  [report appendFormat:@"\n=== Full source-generated %@ group ===\n",group];Present(view,report);
  if([rows count]!=expectedCount){[report appendFormat:@"[FAIL] %@ manifest count %lu, expected %lu.\n",group,[rows count],expectedCount];return nil;}
  NSDictionary *first=[rows objectAtIndex:0];NSString *file=[first objectForKey:@"library"];
  NSData *bytes=[NSData dataWithContentsOfFile:[root stringByAppendingPathComponent:file]];
  if(!bytes){[report appendFormat:@"[FAIL] %@ full source group bytes missing.\n",group];return nil;}
  dispatch_data_t data=dispatch_data_create([bytes bytes],[bytes length],dispatch_get_global_queue(0,0),0);
  NSError *error=nil;id<MTLLibrary> lib=data?[device newLibraryWithData:data error:&error]:nil;
  [(id)data release];
  [report appendFormat:@"[%@] %@ full library load %lu bytes: %@\n",lib?@"PASS":@"FAIL",group,[bytes length],ErrorText(error)];
  if(!lib)return nil;
  NSArray *actual=[lib functionNames];NSUInteger correct=0;
  for(NSUInteger i=0;i<expectedCount;i++){
    NSDictionary *row=[rows objectAtIndex:i];NSString *name=[row objectForKey:@"entrypoint"];
    NSUInteger stage=[(NSNumber *)[row objectForKey:@"stage"] unsignedLongValue];
    NSArray *constants=[row objectForKey:@"constants"];
    id<MTLFunction> f=[lib newFunctionWithName:name];BOOL metaOK=1;
    // Apple docs: a function returned without specialization may ONLY be
    // queried for functionConstantsDictionary when constants exist, not type.
    if([constants count]>0) {
      NSDictionary *got=f?[(id<V3Function>)f functionConstantsDictionary]:nil;
      metaOK=[got count]==[constants count];
      for(NSUInteger k=0;k<[constants count];k++){
        NSDictionary *expectedConst=[constants objectAtIndex:k];NSString *n=[expectedConst objectForKey:@"name"];
        MTLFunctionConstant *c=[got objectForKey:n];NSUInteger type=[(NSNumber *)[expectedConst objectForKey:@"type"] unsignedLongValue],idx=[(NSNumber *)[expectedConst objectForKey:@"index"] unsignedLongValue],req=[(NSNumber *)[expectedConst objectForKey:@"required"] unsignedLongValue];
        BOOL match=c&&[[c name] isEqualToString:n]&&[c type]==type&&[c index]==idx&&[c required]==req;
        metaOK=metaOK&&match;[report appendFormat:@"[%@] %@ constant %@ index=%lu type=%lu required=%@\n",match?@"PASS":@"FAIL",name,n,c?[c index]:0,c?[c type]:0,c&&[c required]?@"yes":@"no"];
      }
      [(id)f release];f=nil;
      // All source-generation CNST entries are independently verified optional.
      // Specialize empty default values for actual type, never use unspecialized
      // function stage/property to satisfy the group gate.
      [report appendFormat:@"Attempting %@ default specialization for actual stage type.\n",name];Present(view,report);
      NSError *err=nil;MTLFunctionConstantValues *defaults=[[MTLFunctionConstantValues alloc] init];
      f=[(id<V3Library>)lib newFunctionWithName:name constantValues:defaults error:&err];[defaults release];
      [report appendFormat:@"[%@] %@ default specialization stage probe: %@\n",f?@"PASS":@"FAIL",name,ErrorText(err)];
    }
    BOOL ok=metaOK&&f&&[actual containsObject:name]&&[f functionType]==stage;
    if(ok)correct++;
    [report appendFormat:@"[%@] %@ %@ type=%lu expected=%lu\n",ok?@"PASS":@"FAIL",group,name,f?[f functionType]:0,stage];
    [(id)f release];Present(view,report);
  }
  BOOL exact=correct==expectedCount&&[actual count]==expectedCount;
  [report appendFormat:@"[%@] %@ metadata inventory %lu/%lu, actual exports=%lu. No complete group GPU execution claim.\n",exact?@"PASS":@"FAIL",group,correct,expectedCount,[actual count]];
  *inventoryPassed=exact;
  // Retain the actual full library for independent selected-pair fixtures even if an unrelated inventory entry failed.
  return lib;
}
typedef struct {float isColorGlyph,useTextColor;unsigned short textColor[4];float textContrast,pad;} V3GlyphFragInfo;
_Static_assert(sizeof(V3GlyphFragInfo)==24,"actual Glyph FragInfo size");
_Static_assert(__builtin_offsetof(V3GlyphFragInfo,textColor)==8,"actual half4");
_Static_assert(__builtin_offsetof(V3GlyphFragInfo,textContrast)==16,"actual contrast");
static id<MTLRenderPipelineState> GlyphPipeline(id<MTLDevice> device,id<MTLLibrary> lib,int specialization,NSString *label,NSMutableString *report){
  id<MTLFunction> v=[lib newFunctionWithName:@"imp_glyph_atlas_vertex_main"];
  MTLFunctionConstantValues *values=[[MTLFunctionConstantValues alloc] init];float constant=(float)specialization;
  if(specialization>=0)[values setConstantValue:&constant type:3 atIndex:0]; // public MTLDataTypeFloat = 3
  NSError *err=nil;
  id<MTLFunction> f=[(id<V3Library>)lib newFunctionWithName:@"imp_glyph_atlas_fragment_main" constantValues:values error:&err];
  [values release];
  [report appendFormat:@"[%@] Glyph %@ actual specialized function (slot0=%d): %@\n",f?@"PASS":@"FAIL",label,specialization,ErrorText(err)];
  if(!v||!f||[v functionType]!=1||[f functionType]!=2){[(id)v release];[(id)f release];return nil;}
  MTLVertexDescriptor *layout=[MTLVertexDescriptor vertexDescriptor];
  for(NSUInteger i=0;i<2;i++){
    MTLVertexAttributeDescriptor *attribute=[[layout attributes] objectAtIndexedSubscript:i];
    [attribute setFormat:29];[attribute setOffset:i*8];[attribute setBufferIndex:30];
  }
  MTLVertexBufferLayoutDescriptor *buffer=[[layout layouts] objectAtIndexedSubscript:30];[buffer setStride:16];[buffer setStepFunction:1];[buffer setStepRate:1];
  MTLRenderPipelineDescriptor *desc=[[MTLRenderPipelineDescriptor alloc] init];
  [desc setVertexFunction:v];[desc setFragmentFunction:f];[desc setVertexDescriptor:layout];
  MTLRenderPipelineColorAttachmentDescriptor *c=[[desc colorAttachments] objectAtIndexedSubscript:0];[c setPixelFormat:70];[c setWriteMask:15];
  err=nil;id<MTLRenderPipelineState> pipe=[device newRenderPipelineStateWithDescriptor:desc error:&err];
  [report appendFormat:@"[%@] Glyph %@ fresh pipeline: %@\n",pipe?@"PASS":@"FAIL",label,ErrorText(err)];
  [desc release];[(id)v release];[(id)f release];return pipe;
}
static BOOL GlyphDraw(id<MTLDevice> device,id<MTLRenderPipelineState> pipeline,BOOL swap,unsigned char expected,NSString *label,NSMutableString *report){
  enum {W=16,H=16,N=W*H*4,G=32};
  // UV=constant .5 at all actual vertices; positions form central half-screen square.
  const float vertices[24]={.5,.5,-.5,-.5, .5,.5,.5,-.5, .5,.5,-.5,.5, .5,.5,-.5,.5, .5,.5,.5,-.5, .5,.5,.5,.5};
  const float identity[16]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
  const V3GlyphFragInfo frag={0,1,{0x3c00,0x3c00,0x3c00,0x3c00},1,0};
  unsigned char texels[16];for(int i=0;i<4;i++){texels[i*4]=swap?192:64;texels[i*4+1]=13;texels[i*4+2]=29;texels[i*4+3]=swap?64:192;}
  id<MTLBuffer> v=MakeInput(device,vertices,sizeof(vertices)),u=MakeInput(device,identity,sizeof(identity)),f=MakeInput(device,&frag,sizeof(frag));
  MTLTextureDescriptor *srcDesc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:70 width:2 height:2 mipmapped:0];
  [srcDesc setStorageMode:0];[srcDesc setUsage:1];id<V3Texture> src=(id<V3Texture>)[device newTextureWithDescriptor:srcDesc];
  MTLTextureDescriptor *dstDesc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:70 width:W height:H mipmapped:0];
  [dstDesc setStorageMode:0];[dstDesc setUsage:4];id<MTLTexture> dst=[device newTextureWithDescriptor:dstDesc];
  MTLSamplerDescriptor *samplerDesc=[[MTLSamplerDescriptor alloc] init];[samplerDesc setMinFilter:0];[samplerDesc setMagFilter:0];[samplerDesc setSAddressMode:0];[samplerDesc setTAddressMode:0];[samplerDesc setNormalizedCoordinates:1];
  id<MTLSamplerState> sampler=[(id<V3Device>)device newSamplerStateWithDescriptor:samplerDesc];[samplerDesc release];
  id<MTLCommandQueue> q=[device newCommandQueue];BOOL ok=0;
  if(!pipeline||!v||!u||!f||!src||!dst||!sampler||!q){[report appendFormat:@"[FAIL] Glyph %@ resources\n",label];goto cleanup;}
  [src replaceRegion:(MTLRegion){{0,0,0},{2,2,1}} mipmapLevel:0 withBytes:texels bytesPerRow:8];
  MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
  MTLRenderPassColorAttachmentDescriptor *ca=[[pass colorAttachments] objectAtIndexedSubscript:0];
  [ca setTexture:dst];[ca setLoadAction:2];[ca setStoreAction:1];[ca setClearColor:(MTLClearColor){0,0,0,0}];
  id<MTLCommandBuffer> cmd=[q commandBuffer];id<V3Encoder> enc=(id<V3Encoder>)[cmd renderCommandEncoderWithDescriptor:pass];if(!enc)goto cleanup;
  [enc setRenderPipelineState:pipeline];[enc setVertexBuffer:u offset:0 atIndex:0];[enc setVertexBuffer:v offset:0 atIndex:30];
  [enc setFragmentBuffer:f offset:0 atIndex:0];[enc setFragmentTexture:src atIndex:0];[enc setFragmentSamplerState:sampler atIndex:0];
  [enc drawPrimitives:3 vertexStart:0 vertexCount:6];[enc endEncoding];[cmd commit];[cmd waitUntilCompleted];
  if([cmd status]!=4){[report appendFormat:@"[FAIL] Glyph %@ completion %lu %@\n",label,[cmd status],ErrorText([cmd error])];goto cleanup;}
  unsigned char pixels[N+G];for(NSUInteger i=0;i<sizeof(pixels);i++)pixels[i]=0xA5;
  [dst getBytes:pixels bytesPerRow:W*4 fromRegion:(MTLRegion){{0,0,0},{W,H,1}} mipmapLevel:0];
  NSUInteger good=0,guards=0;for(NSUInteger y=0;y<H;y++)for(NSUInteger x=0;x<W;x++){
    unsigned char e=(x>=4&&x<12&&y>=4&&y<12)?expected:0;
    BOOL match=1;for(NSUInteger c=0;c<4;c++)if(pixels[(y*W+x)*4+c]!=e)match=0;
    if(match)good++;
  }
  for(NSUInteger i=N;i<N+G;i++)if(pixels[i]==0xA5)guards++;
  unsigned char texelReadback[16];[src getBytes:texelReadback bytesPerRow:8 fromRegion:(MTLRegion){{0,0,0},{2,2,1}} mipmapLevel:0];
  BOOL texelUnchanged=1;for(NSUInteger i=0;i<16;i++)if(texels[i]!=texelReadback[i])texelUnchanged=0;
  BOOL inputs=InputIntact(v,vertices,sizeof(vertices))&&InputIntact(u,identity,sizeof(identity))&&InputIntact(f,&frag,sizeof(frag))&&texelUnchanged;
  ok=good==W*H&&guards==G&&inputs;
  NSUInteger c=(8*W+8)*4;
  [report appendFormat:@"[%@] Glyph %@ texture R=%u A=%u expect center RGBA=%u, observed %u,%u,%u,%u; %lu/256 pixels, %lu/32 guards, inputs %@, status=%lu\n",ok?@"PASS":@"FAIL",label,texels[0],texels[3],expected,pixels[c],pixels[c+1],pixels[c+2],pixels[c+3],good,guards,inputs?@"intact":@"changed",[cmd status]];
cleanup:
  [(id)v release];[(id)u release];[(id)f release];[(id)src release];[(id)dst release];[(id)sampler release];[(id)q release];return ok;
}
static BOOL GlyphGate(id<MTLDevice> device,id<MTLLibrary> entity,NSMutableString *report){
  [report appendFormat:@"\n=== Glyph actual optional constant specialization from full Entity ===\n"];
  if(!entity){[report appendFormat:@"[NOT RUN] Full Entity inventory/load unavailable; no fallback.\n"];return 0;}
  const int specs[]={-1,1,0,1};NSString *labels[]={@"default empty constant values",@"explicit alpha 1",@"explicit red 0",@"fresh alpha 1 again"};
  NSUInteger passes=0,total=0;
  for(int i=0;i<4;i++){
    id<MTLRenderPipelineState> p=GlyphPipeline(device,entity,specs[i],labels[i],report);
    if(p){for(int swap=0;swap<2;swap++){
      unsigned char value=specs[i]==0?(swap?192:64):(swap?64:192);
      if(GlyphDraw(device,p,swap,value,labels[i],report))passes++;
    }}total+=2;[(id)p release];
  }
  BOOL ok=passes==total;[report appendFormat:@"[%@] Glyph specialization exact stage pair, 4 fresh pipelines × 2 texture controls = %lu/%lu completed.\n",ok?@"PASS":@"FAIL",passes,total];return ok;
}
