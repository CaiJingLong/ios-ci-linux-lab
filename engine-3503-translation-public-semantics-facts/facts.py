#!/usr/bin/env python3
# Numeric/ownership observations from own public client only. No raw SIL/IR/object/framework SDK output.
import pathlib,re,json,sys
mode,w,out,extra=sys.argv[1:];w=pathlib.Path(w);out=pathlib.Path(out)
def write(n,x):(out/n).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
if mode=='failure':
    errors={f.name:[re.sub(r'/(?:Applications|Users)/[^ ]+','<runner-path>',l)[:240] for l in f.read_text(errors='replace').splitlines() if 'error:' in l][:6] for f in w.glob('*.log')}
    write('failure.json',{'exit':int(extra),'errors':errors,'no_raw_outputs':True});sys.exit(0)
ir=(w/'public.ll').read_text();sil=(w/'public.sil').read_text()
names={
'frame':'$s7SwiftUI4ViewPAAE5frame8minWidth05idealF003maxF00E6Height0gI00hI09alignmentQr12CoreGraphics7CGFloatVSg_A5oA9AlignmentVtF',
'allowsHitTesting':'$s7SwiftUI4ViewPAAE16allowsHitTestingyQrSbF',
'translationPresentation':'$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtF',
'colorClear':'$s7SwiftUI5ColorV5clearACvgZ','alignmentCenter':'$s7SwiftUI9AlignmentV6centerACvgZ',
'bindingFactory':'$s7SwiftUI7BindingV3get3setACyxGxyc_yxctcfC',
'anchorRect':'$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE4rectyAEyAG_GAGFZ',
'anchorBounds':'$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE6boundsAEyAG_GvgZ',
'hostingAllocatingInit':'$s7SwiftUI19UIHostingControllerC8rootViewACyxGx_tcfC',
'anchorEnumMetadata':'$s7SwiftUI23PopoverAttachmentAnchorOMa',
}
def splitargs(line,start):
    pos=start;depth=1;last=pos;params=[]
    while pos<len(line):
        c=line[pos]
        if c in '([{<':depth+=1
        elif c in ')]}>':
            depth-=1
            if depth==0:
                if line[last:pos].strip():params.append(line[last:pos])
                return params,line[pos+1:]
        elif c==',' and depth==1:params.append(line[last:pos]);last=pos+1
        pos+=1
    raise ValueError('unbalanced')
def own(x):
    return re.findall(r'@(in_guaranteed|inout_aliasable|inout|in|out|owned|guaranteed|callee_guaranteed|callee_owned|thick|unowned|noescape)\b',x)
def irvalue(x):
    m=re.search(r'\{[^}]*\}|<[^>]*>|\[[^\]]*\]|\b(?:ptr|void|i\d+|half|float|double)\b|%[^ ,()]+',x)
    t=m.group() if m else 'unknown'
    if t.startswith(('{','<','[')):t=re.findall(r'\b(?:ptr|i\d+|half|float|double)\b',t)
    elif t.startswith('%'):t='named_type'
    attrs=[a for a in ('sret','byval','inreg','swiftself','swiftasync','swifterror','zeroext','signext','noalias','readonly','nocapture','returned') if re.search(r'\b'+a+r'\b',x)]
    const=re.search(r'\s(-?\d+|(?:0x[0-9A-Fa-f]+)|true|false|null|undef|poison)$',x.strip())
    return {'type':t,'attrs':attrs,'numeric_or_null_literal':const.group(1) if const else None,'dynamic_operand':not bool(const)}
result={}
for label,sym in names.items():
    calls=[];silrows=[]
    for line in ir.splitlines():
        if 'call swiftcc ' not in line:continue
        m=re.search(r'@(?:"([^"]+)"|([^\s(]+))\(',line)
        if not m or (m.group(1) or m.group(2))!=sym:continue
        args,_=splitargs(line,m.end())
        calls.append([irvalue(x) for x in args])
    for line in sil.splitlines():
        if not ('function_ref @'+sym+' :' in line or ('sil ' in line and '@'+sym+' :' in line)):continue
        conv=re.search(r'\$@convention\(([^)]+)\)\s*',line)
        if not conv:continue
        pos=conv.end()
        depth=0
        while pos<len(line):
            c=line[pos]
            if c=='<':depth+=1
            elif c=='>':depth-=1
            elif c=='(' and depth==0:break
            pos+=1
        if pos==len(line):continue
        params,tail=splitargs(line,pos+1)
        # Ownership tokens + generic count only. No SIL instruction or source body.
        row={'convention':conv[1],'arg_ownership':[own(x) for x in params],'return_ownership':own(tail),'arg_count':len(params)}
        if row not in silrows:silrows.append(row)
    result[label]={'public_symbol':sym,'actual_call_arg_facts':calls,'actual_SIL_ownership_facts':silrows}
# Own compiler default edge thunk's numeric return, if present.
edge=[]
for m in re.finditer(r'(?m)^define [^\n]*translationPresentation[^\n]*FfA2_[^\n]*\{\n(.*?)^\}',ir,re.S|re.M):
    if 'translationPresentation' not in m.group().splitlines()[0]:continue
    edge += [int(x) for x in re.findall(r'\bret i8 (\d+)\b',m.group(1))]
case_sym='$s7SwiftUI23PopoverAttachmentAnchorO4rectyAcA0E0V6SourceVySo6CGRectV_GcACmFWC'
tag_global=any(case_sym in l and re.search(r'external (?:global|constant) i32',l) for l in ir.splitlines())
tag_load=any(case_sym in l and 'load i32' in l for l in ir.splitlines())
enumw=[]
for l in ir.splitlines():
    if 'getelementptr' in l and 'valueWitnesses' in l and re.search(r'(?i)enum',l):
        enumw += [int(x) for x in re.findall(r'i32 (\d+)',l)]
tag_calls=sum(1 for l in ir.splitlines() if 'call ' in l and re.search(r'(?i)destructiveInjectEnumTag',l))
# Closure thunks from own public client only; normalize Swiftcc input/ref context and return.
closure=[]
for l in ir.splitlines():
    if not l.startswith('define ') or 'swiftcc ' not in l or 'PublicTreeReference' not in l or not re.search(r'cfU[_0-9]|cfU.*TA',l):continue
    m=re.search(r'@(?:"([^"]+)"|([^\s(]+))\(',l)
    if not m:continue
    args,_=splitargs(l,m.end())
    ret=l[:m.start()].rsplit('swiftcc ',1)[1].strip()
    closure.append({'own_symbol':m.group(1) or m.group(2),'return':irvalue(ret),'parameters':[irvalue(x) for x in args]})
linked=[x.strip() for x in (w/'linked.txt').read_text().splitlines() if 'translationPresentation' in x]
write('public-semantics-facts.json',{'scope':'Actual Apple-local public consumer numerical argument and ownership conventions only; no raw compiler IR/SIL/SDK/modules/source/object exported.','toolchain':(w/'toolchain.txt').read_text().splitlines(),'actual_strict_link':True,'calls':result,'actual_default_edge_numeric_constants':sorted(set(edge)),'actual_enum_case_symbol':case_sym,'enum_case_exported_i32_tag_declaration':tag_global,'enum_case_tag_i32_load':tag_load,'actual_enum_VWT_GEP_indices':enumw,'actual_inject_tag_call_count':tag_calls,'own_closure_call_abi_facts':closure,'actual_weak_overlay_imports':linked})
assert all(result[k]['actual_call_arg_facts'] for k in ('frame','allowsHitTesting','translationPresentation','bindingFactory','hostingAllocatingInit'))
assert all(result[k]['actual_SIL_ownership_facts'] for k in ('frame','allowsHitTesting','translationPresentation','bindingFactory','hostingAllocatingInit'))
assert len(linked)==2 and all('weak external' in x for x in linked)
