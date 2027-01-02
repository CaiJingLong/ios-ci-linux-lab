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
# Separate actual compiler reference verifies the public symbolic type grammar and one real witness index.
# No reference module is available to the ABI-only driver.
reference=(w/'reference.ll').read_text()
seed=symbols['make']+'QOMQ'; layer=symbols['decorate']+'QOMQ'; host='$s15LabOpaquePublic7HostingCMn'
ref_lines=[l for l in reference.splitlines() if l.startswith('@"symbolic ') and 'section "swift5_typeref"' in l]
seed_line=next(l for l in ref_lines if seed in l and layer not in l and host not in l)
layer_line=next(l for l in ref_lines if seed in l and layer in l and host not in l)
host_line=next(l for l in ref_lines if seed in l and layer in l and host in l)
assert all(x in seed_line for x in ('i8 2','[4 x i8] c"yQo_"'))
assert all(x in layer_line for x in ('i8 2','[1 x i8] c"y"','[7 x i8] c"yQo_Qo_"'))
assert all(x in host_line for x in ('i8 2','[1 x i8] c"y"','[8 x i8] c"yQo_Qo_G"'))
def actual_length(l):
    ref=l.split(' = ',1)[0]
    mr=next(x for x in reference.splitlines() if ' hidden constant { i32, i32 }' in x and ref in x)
    m=re.search(r', i32 (\d+) }, align',mr);assert m,mr
    return int(m.group(1))
lengths={'seed':actual_length(seed_line),'layer':actual_length(layer_line),'host':actual_length(host_line)}
assert lengths=={'seed':9,'layer':18,'host':25},lengths
calls=[l for l in reference.splitlines() if 'call swiftcc ptr @swift_getOpaqueTypeConformance2(' in l and seed in l]
indices={int(m.group(1)) for l in calls if (m:=re.search(r'i64\s+(\d+)\)',l))}
assert len(indices)==1 and min(indices)>0,(calls,indices)
seed_idx=indices.pop()
assert any('call swiftcc ptr @swift_getTypeByMangledNameInContext2' in l for l in reference.splitlines())
assert not any('call swiftcc ptr @swift_getOpaqueTypeConformance2(' in l and layer in l for l in reference.splitlines())
assert any('call ptr %InitializeWithCopy(' in l for l in reference.splitlines())
assert any('call void %Destroy(' in l for l in reference.splitlines())
(out/'reference-witness-index.json').write_text(json.dumps({'seed_conformance_argument_index':seed_idx,'layer_conformance_no_direct_lookup':True,'actual_symbolic_type_lengths':lengths,'type_lookup':'swift_getTypeByMangledNameInContext2','actual_vwt_initializeWithCopy_destroy_calling_convention':'C','separate_reference_compiler_only':True},indent=2))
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
assert decorate_owner=='borrowed' and hosting_owner=='consumed'
seed_desc=q(seed);layer_desc=q(layer);host_desc=q(host);node_desc=q('$s15LabOpaquePublic4NodeMp')
lines=['target triple = "aarch64-unknown-linux-gnu"',
       seed_desc+' = external constant i8',layer_desc+' = external constant i8',host_desc+' = external constant i8',node_desc+' = external constant i8',
       '@lab_got_seed = private global ptr '+seed_desc,
       '@lab_got_layer = private global ptr '+layer_desc,
       '@lab_got_host = private global ptr '+host_desc,
       'declare swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr,i64,ptr,ptr)',
       'declare swiftcc ptr @swift_getOpaqueTypeConformance2(ptr,ptr,i64)',
       'declare ptr @swift_conformsToProtocol(ptr,ptr)',
       'declare swiftcc {ptr,i64} @swift_getGenericMetadata(i64,ptr,ptr)',
       'declare void @swift_release(ptr)',
       'declare ptr @lab_allocate(ptr)','declare void @free(ptr)','declare i64 @lab_callback(i64)','declare i32 @lab_verify(i64,i64)',
       'declare void @lab_check_witness(ptr,ptr,ptr,ptr,ptr,i64)']
# Independently assemble the self-owned symbolic reference using open Swift relative
# context-descriptor reference opcode 2 and the compiler-measured public opaque grammar.
# No fake metadata, no copied provider or Apple implementation.
def typeref(name,descs,tail):
    fields=[];values=[]
    for i,x in enumerate(descs):
        fields += ['i8','i32']
        values += ['i8 2',None]
        if i+1<len(descs): fields+=['[1 x i8]'];values+=['[1 x i8] c"y"']
    fields += [f'[{len(tail)} x i8]','i8'];values += [f'[{len(tail)} x i8] c"{tail}"','i8 0']
    typ='<{ '+', '.join(fields)+' }>'
    for i,x in enumerate(descs):
        idx=3*i+1
        values[idx]=f'i32 trunc (i64 sub (i64 ptrtoint (ptr @lab_got_{x} to i64), i64 ptrtoint (ptr getelementptr inbounds ({typ}, ptr @lab_type_{name}, i32 0, i32 {idx}) to i64)) to i32)'
    return f'@lab_type_{name} = private constant {typ} <{{ '+', '.join(values)+' }>, section "swift5_typeref", align 2'
lines += [typeref('seed',['seed'],'yQo_'),typeref('layer',['layer','seed'],'yQo_Qo_'),typeref('host',['host','layer','seed'],'yQo_Qo_G')]
lines += [declaration(k) for k in symbols]
lines += ['define swiftcc i64 @lab_transform(i64 %v, ptr swiftself %ctx) {',
          '  %r = call i64 @lab_callback(i64 %v)','  ret i64 %r','}',
          'define void @destroyValue(ptr %metadata, ptr %value) {',
          '  %before = getelementptr ptr, ptr %metadata, i64 -1',
          '  %table = load ptr, ptr %before, align 8',
          '  %slot = getelementptr ptr, ptr %table, i64 1',
          '  %destroy = load ptr, ptr %slot, align 8',
          '  call void %destroy(ptr %value, ptr %metadata)',
          '  ret void','}',
          'define void @copyValue(ptr %metadata, ptr %dest, ptr %src) {',
          '  %before = getelementptr ptr, ptr %metadata, i64 -1',
          '  %table = load ptr, ptr %before, align 8',
          '  %slot = getelementptr ptr, ptr %table, i64 2',
          '  %copy = load ptr, ptr %slot, align 8',
          '  %result = call ptr %copy(ptr %dest, ptr %src, ptr %metadata)',
          '  ret void','}',
          'define i32 @main() {',
          f"  %seedMeta = call swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr @lab_type_seed, i64 {lengths['seed']}, ptr null, ptr null)",
          f"  %layerMeta = call swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr @lab_type_layer, i64 {lengths['layer']}, ptr null, ptr null)",
          f"  %hostMeta = call swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr @lab_type_host, i64 {lengths['host']}, ptr null, ptr null)",
          f'  %seedWitness = call swiftcc ptr @swift_getOpaqueTypeConformance2(ptr null, ptr {seed_desc}, i64 {seed_idx})',
          f'  %seedQuery = call ptr @swift_conformsToProtocol(ptr %seedMeta, ptr {node_desc})',
          f'  %layerQuery = call ptr @swift_conformsToProtocol(ptr %layerMeta, ptr {node_desc})',
          '  %hostArgs = alloca [2 x ptr], align 8',
          '  %hostArgs1 = getelementptr ptr, ptr %hostArgs, i64 1',
          '  store ptr %layerMeta, ptr %hostArgs, align 8',
          '  store ptr %layerQuery, ptr %hostArgs1, align 8',
          f'  %canonical = call swiftcc {{ptr,i64}} @swift_getGenericMetadata(i64 0, ptr %hostArgs, ptr {host_desc})',
          '  %canonicalMeta = extractvalue {ptr,i64} %canonical, 0',
          '  %canonicalState = extractvalue {ptr,i64} %canonical, 1',
          '  call void @lab_check_witness(ptr %seedWitness, ptr %seedQuery, ptr %layerQuery, ptr %hostMeta, ptr %canonicalMeta, i64 %canonicalState)',
          '  %seedBuf = call ptr @lab_allocate(ptr %seedMeta)',
          '  %layerBuf = call ptr @lab_allocate(ptr %layerMeta)',
          '  '+invoke('make',['%seedBuf','41'])]
if d['decorate']['args'][2]=='i64':
    lines+=['  %fnword = ptrtoint ptr @lab_transform to i64']; closure=['%fnword','0']
else:closure=['@lab_transform','null']
lines+=['  '+invoke('decorate',['%layerBuf','%seedBuf']+closure+['%seedMeta','%seedQuery']),
         '  %hostBuf = call ptr @lab_allocate(ptr %layerMeta)',
         '  call void @copyValue(ptr %layerMeta, ptr %hostBuf, ptr %layerBuf)',
         '  %host = '+invoke('hosting',['%hostBuf','%hostMeta']),
         '  call void @free(ptr %hostBuf)','  %answer = '+invoke('read',['%host']),
         '  call void @swift_release(ptr %host)',
         '  call void @destroyValue(ptr %layerMeta, ptr %layerBuf)',
         '  call void @free(ptr %layerBuf)',
         '  call void @destroyValue(ptr %seedMeta, ptr %seedBuf)',
         '  call void @free(ptr %seedBuf)',
         '  %life = '+invoke('counts',[]),
         '  %r = call i32 @lab_verify(i64 %answer,i64 %life)','  ret i32 %r','}']
(w/'driver.ll').write_text('\n'.join(lines)+'\n')
(out/'driver.ll').write_text((w/'driver.ll').read_text())
print('OWN_COMPILER_SYMBOLIC_CHAIN_AND_ACTUAL_PUBLIC_ABI_OWNERSHIP_MEASURED')
