#!/usr/bin/env python3
# Build an independent ABI client from own provider's compiler-measured signatures.
# No Swift interface/module is read. No provider compiled code is copied or regenerated.
import re,json,pathlib,sys
w,out=map(pathlib.Path,sys.argv[1:]); ir=(w/'provider.ll').read_text();sil=(w/'provider.sil').read_text()
symbols={
'make':'$s15LabOpaquePublic8makeSeedyQrs6UInt64VF',
'decorate':'$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlF',
'hosting':'$s15LabOpaquePublic7HostingC4rootACyxGx_tcfC',
'read':'$s15LabOpaquePublic7HostingC4reads6UInt64VyF',
'counts':'$s15LabOpaquePublic15lifecycleCountss6UInt64VyF',
}
def signature(symbol):
    line=next(l for l in ir.splitlines() if l.startswith('define ') and ('@"'+symbol+'"(' in l or '@'+symbol+'(' in l))
    m=re.search(r'swiftcc\s+(.*?)\s+@"?'+re.escape(symbol)+r'"?\(',line);assert m,line
    start=m.end(); pos=start; last=start; depth=1;args=[]
    while pos<len(line):
        c=line[pos]
        if c in '([{<':depth+=1
        elif c in ')]}>':
            depth-=1
            if depth==0:
                if line[last:pos].strip():args.append(line[last:pos])
                break
        elif c==',' and depth==1:args.append(line[last:pos]);last=pos+1
        pos+=1
    def t(x):
        m=re.search(r'\{[^}]*\}|\b(?:void|ptr|i64|i1)\b',x);assert m,x
        return m.group()
    def a(x):return [k for k in ('sret','swiftself','swifterror','swiftasync','signext','zeroext','byval') if re.search(r'\b'+k+r'\b',x)]
    own_sil=[l for l in sil.splitlines() if re.match(r'^sil\b',l) and ('@'+symbol+' :' in l)]
    return {'ret':t(m[1]),'args':[t(v) for v in args],'attrs':[a(v) for v in args],'own_sil_signature_lines':own_sil,'own_ir_signature_line':line}
d={k:signature(v) for k,v in symbols.items()}
# A separate ordinary Swift reference client proves the compiler's actual underlying
# descriptor argument index. It is not linked into and supplies no interface to the ABI driver.
reference=(w/'reference.ll').read_text()
indices={}
for a in ('make','decorate'):
    sym=symbols[a]+'QOMQ'
    lines=[line for line in reference.splitlines() if 'call swiftcc ptr @swift_getOpaqueTypeConformance2(' in line and sym in line]
    nums={int(m.group(1)) for l in lines if (m:=re.search(r'i64\s+(\d+)\)',l))}
    assert len(nums)==1 and min(nums)>0,(a,lines,nums)
    indices[a]=nums.pop()
(out/'reference-witness-index.json').write_text(json.dumps({'compiler_measured_conformance_argument_indices':indices,'metadata_argument_index':0,'separate_reference_compiler_only':True},indent=2))

(out/'provider-abi-facts.json').write_text(json.dumps(d,indent=2)+'\n')
# Exact public shapes and ownership from our actual provider, no assumptions about Apple.
assert d['make']['ret']=='void' and d['make']['args']==['ptr','i64'] and d['make']['attrs'][0]==['sret']
assert d['decorate']['ret']=='void' and d['decorate']['args'] in (['ptr','ptr','ptr','ptr','ptr','ptr'],['ptr','ptr','i64','i64','ptr','ptr'])
assert d['decorate']['attrs'][0]==['sret']
assert d['hosting']['ret']=='ptr' and d['hosting']['args']==['ptr','ptr'] and d['hosting']['attrs'][-1]==['swiftself']
assert d['read']['ret']=='i64' and d['read']['args']==['ptr'] and d['read']['attrs'][0]==['swiftself']
assert d['counts']['ret']=='i64' and d['counts']['args']==[]
# Do not guess whether a generic argument consumes the source buffer.
def ownership(k):
    lines=d[k]['own_sil_signature_lines'];assert lines,(k,lines)
    l=lines[0]
    # First generic Root/Content parameter, not result opaque ownership.
    m=re.search(r'\(@in_guaranteed\s+(?:Root|Content)\b|\(@in\s+(?:Root|Content)\b',l)
    assert m,(k,l)
    return 'borrowed' if '@in_guaranteed' in m.group() else 'consumed'
decorate_owner=ownership('decorate');hosting_owner=ownership('hosting')
(out/'ownership.json').write_text(json.dumps({'decorate_root':decorate_owner,'hosting_root':hosting_owner,'source':'actual own provider SIL function signature'},indent=2))
def q(s):return '@"'+s+'"'
def callarg(t,a):
    assert not any(x in a for x in ('swifterror','swiftasync','byval'))
    return t+(' '+' '.join('sret(i8)' if x=='sret' else x for x in a) if a else '')
def declaration(k):
    v=d[k];return 'declare swiftcc '+v['ret']+' '+q(symbols[k])+'('+', '.join(callarg(t,a) for t,a in zip(v['args'],v['attrs']))+')'
def invoke(k,values): 
    v=d[k];assert len(values)==len(v['args'])
    return 'call swiftcc '+v['ret']+' '+q(symbols[k])+'('+', '.join(callarg(t,a)+' '+x for t,a,x in zip(v['args'],v['attrs'],values))+')'
seed_desc=q(symbols['make']+'QOMQ');layer_desc=q(symbols['decorate']+'QOMQ');host_desc=q('$s15LabOpaquePublic7HostingCMn')
lines=['target triple = "aarch64-unknown-linux-gnu"',
       seed_desc+' = external constant i8',layer_desc+' = external constant i8',host_desc+' = external constant i8',
       'declare swiftcc {ptr,i64} @swift_getOpaqueTypeMetadata2(i64,ptr,ptr,i64)',
       'declare swiftcc ptr @swift_getOpaqueTypeConformance2(ptr,ptr,i64)',
       'declare swiftcc {ptr,i64} @swift_getGenericMetadata(i64,ptr,ptr)',
       'declare void @swift_release(ptr)',
       'declare ptr @lab_allocate(ptr)','declare void @free(ptr)','declare i64 @lab_callback(i64)','declare i32 @lab_verify(i64,i64)',
       'declare void @llvm.trap()']
lines += [declaration(k) for k in symbols]
lines += ['define swiftcc i64 @lab_transform(i64 %v, ptr swiftself %ctx) {',
          '  %r = call i64 @lab_callback(i64 %v)','  ret i64 %r','}',
          'define void @destroyValue(ptr %metadata, ptr %value) {',
          '  %before = getelementptr ptr, ptr %metadata, i64 -1',
          '  %table = load ptr, ptr %before, align 8',
          '  %slot = getelementptr ptr, ptr %table, i64 1',
          '  %destroy = load ptr, ptr %slot, align 8',
          '  call swiftcc void %destroy(ptr %value, ptr %metadata)',
          '  ret void','}',
          'define void @checkComplete(i64 %state) {',
          '  %ok = icmp eq i64 %state, 0','  br i1 %ok, label %good, label %bad',
          'bad:','  call void @llvm.trap()','  unreachable','good:','  ret void','}',
          'define i32 @main() {',
          f'  %m0 = call swiftcc {{ptr,i64}} @swift_getOpaqueTypeMetadata2(i64 0, ptr null, ptr {seed_desc}, i64 0)',
          '  %seedMeta = extractvalue {ptr,i64} %m0, 0','  %state0 = extractvalue {ptr,i64} %m0, 1','  call void @checkComplete(i64 %state0)',
          f"  %seedWitness = call swiftcc ptr @swift_getOpaqueTypeConformance2(ptr null, ptr {seed_desc}, i64 {indices['make']})",
          '  %seedBuf = call ptr @lab_allocate(ptr %seedMeta)',
          '  '+invoke('make',['%seedBuf','41']),
          '  %args1 = alloca [2 x ptr], align 8','  %args1b = getelementptr ptr, ptr %args1, i64 1',
          '  store ptr %seedMeta, ptr %args1, align 8','  store ptr %seedWitness, ptr %args1b, align 8',
          f'  %m1 = call swiftcc {{ptr,i64}} @swift_getOpaqueTypeMetadata2(i64 0, ptr %args1, ptr {layer_desc}, i64 0)',
          '  %layerMeta = extractvalue {ptr,i64} %m1, 0','  %state1 = extractvalue {ptr,i64} %m1, 1','  call void @checkComplete(i64 %state1)',
          f"  %layerWitness = call swiftcc ptr @swift_getOpaqueTypeConformance2(ptr %args1, ptr {layer_desc}, i64 {indices['decorate']})",
          '  %layerBuf = call ptr @lab_allocate(ptr %layerMeta)']
if d['decorate']['args'][2]=='i64':
    lines+=['  %fnword = ptrtoint ptr @lab_transform to i64']; closure=['%fnword','0']
else:closure=['@lab_transform','null']
lines+=['  '+invoke('decorate',['%layerBuf','%seedBuf']+closure+['%seedMeta','%seedWitness'])]
if decorate_owner=='borrowed':lines+=['  call void @destroyValue(ptr %seedMeta, ptr %seedBuf)']
lines+=['  call void @free(ptr %seedBuf)',
         '  %args2 = alloca [2 x ptr], align 8','  %args2b = getelementptr ptr, ptr %args2, i64 1',
         '  store ptr %layerMeta, ptr %args2, align 8','  store ptr %layerWitness, ptr %args2b, align 8',
         f'  %hm = call swiftcc {{ptr,i64}} @swift_getGenericMetadata(i64 0, ptr %args2, ptr {host_desc})',
         '  %hostMeta = extractvalue {ptr,i64} %hm, 0','  %state2 = extractvalue {ptr,i64} %hm, 1','  call void @checkComplete(i64 %state2)',
         '  %host = '+invoke('hosting',['%layerBuf','%hostMeta'])]
if hosting_owner=='borrowed':lines+=['  call void @destroyValue(ptr %layerMeta, ptr %layerBuf)']
lines+=['  call void @free(ptr %layerBuf)','  %answer = '+invoke('read',['%host']),
         '  call void @swift_release(ptr %host)','  %life = '+invoke('counts',[]),
         '  %r = call i32 @lab_verify(i64 %answer,i64 %life)','  ret i32 %r','}']
(w/'driver.ll').write_text('\n'.join(lines)+'\n')
(out/'driver.ll').write_text((w/'driver.ll').read_text())
print('OWN_PROVIDER_EXACT_PUBLIC_ABI_AND_OWNERSHIP_MEASURED')
