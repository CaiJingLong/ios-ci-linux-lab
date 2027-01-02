#!/usr/bin/env python3
# Output factual booleans and normalized call shapes only.
# Never print or upload .tbd texts, SDK module/header data, actual Swift IR, objects or dylibs.
import pathlib,json,sys,re,hashlib
mode,w,out,extra=sys.argv[1:];w=pathlib.Path(w);out=pathlib.Path(out)
def write(n,x):(out/n).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
if mode=='failure':
    errs={f.name:[re.sub(r'/(?:Applications|Users)/[^ ]+','<runner-path>',l)[:240] for l in f.read_text(errors='replace').splitlines() if 'error:' in l][:8] for f in w.glob('*.log')}
    write('failure.json',{'exit':int(extra),'errors':errs,'no_raw_artifacts_uploaded':True})
    sys.exit(0)
sdk=pathlib.Path(extra)
frame='_$s7SwiftUI4ViewPAAE5frame8minWidth05idealF003maxF00E6Height0gI00hI09alignmentQr12CoreGraphics7CGFloatVSg_A5oA9AlignmentVtF'
hit='_$s7SwiftUI4ViewPAAE16allowsHitTestingyQrSbF'
translation='_$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtF'
calls={
'frame':frame,'allowsHitTesting':hit,'translationPresentation':translation,
'colorClear':'_$s7SwiftUI5ColorV5clearACvgZ','alignmentCenter':'_$s7SwiftUI9AlignmentV6centerACvgZ',
'bindingFactory':'_$s7SwiftUI7BindingV3get3setACyxGxyc_yxctcfC',
'anchorRect':'_$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE4rectyAEyAG_GAGFZ',
'anchorBounds':'_$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE6boundsAEyAG_GvgZ',
'hostingAllocatingInit':'_$s7SwiftUI19UIHostingControllerC8rootViewACyxGx_tcfC',
'anchorEnumMetadata':'_$s7SwiftUI23PopoverAttachmentAnchorOMa',
}
candidates={
'frame_opaque_descriptor':frame+'QOMQ','allows_hit_testing_opaque_descriptor':hit+'QOMQ','translation_opaque_descriptor':translation+'QOMQ',
'Binding_metadata_accessor':'_$s7SwiftUI7BindingVMa','Binding_nominal_descriptor':'_$s7SwiftUI7BindingVMn',
'Color_metadata_accessor':'_$s7SwiftUI5ColorVMa','Color_nominal_descriptor':'_$s7SwiftUI5ColorVMn','Color_View_witness':'_$s7SwiftUI5ColorVAA4ViewAAWP',
'Alignment_metadata_accessor':'_$s7SwiftUI9AlignmentVMa','Alignment_nominal_descriptor':'_$s7SwiftUI9AlignmentVMn',
'Anchor_metadata_accessor':'_$s7SwiftUI6AnchorVMa','Anchor_Source_metadata_accessor':'_$s7SwiftUI6AnchorV6SourceVMa',
'PopoverAttachmentAnchor_metadata_accessor':'_$s7SwiftUI23PopoverAttachmentAnchorOMa','Edge_metadata_accessor':'_$s7SwiftUI4EdgeOMa',
'UIHostingController_metadata_accessor':'_$s7SwiftUI19UIHostingControllerCMa','UIHostingController_nominal_descriptor':'_$s7SwiftUI19UIHostingControllerCMn',
'AnyView_metadata_accessor':'_$s7SwiftUI7AnyViewVMa',
'View_protocol_descriptor':'_$s7SwiftUI4ViewMp',
}
def sections(text):
    # TAPI v4 text export/reexport groups, no source or raw snippets emitted.
    rows=list(re.finditer(r'(?m)^([A-Za-z][A-Za-z0-9_-]*):\s*',text))
    result=[]
    for i,m in enumerate(rows):
        section=m[1]; end=rows[i+1].start() if i+1<len(rows) else len(text)
        if section not in ('exports','reexports','reexported-symbols'):continue
        body=text[m.end():end]
        groups=list(re.finditer(r'(?m)^\s*-\s*targets:\s*\[([^\]]+)\]',body))
        if not groups:
            result.append((section,[],body))
        for j,g in enumerate(groups):
            e=groups[j+1].start() if j+1<len(groups) else len(body)
            targets=[x.strip().strip("'\"") for x in g[1].split(',')]
            result.append((section,targets,body[g.end():e]))
    return result
providers={}
for label in ('SwiftUI','SwiftUICore','_Translation_SwiftUI'):
    p=sdk/'System/Library/Frameworks'/f'{label}.framework'/f'{label}.tbd'
    if not p.is_file() and label=='SwiftUICore':
        options=[sdk/'System/Library/Frameworks/SwiftUI.framework/Frameworks/SwiftUICore.framework/SwiftUICore.tbd',sdk/'System/Library/PrivateFrameworks/SwiftUICore.framework/SwiftUICore.tbd']
        p=next((x for x in options if x.is_file()),p)
    if not p.is_file():
        providers[label]={'exists':False,'recognized_export_groups':0,'symbols':{}}
        continue
    raw=p.read_text(errors='strict')
    groups=sections(raw)
    facts={}
    for name,symbol in {**candidates,**{f'public_call_{k}':v for k,v in calls.items()}}.items():
        pat=r'(?<![A-Za-z0-9_$])'+re.escape(symbol)+r'(?![A-Za-z0-9_$])'
        places=[{'section':kind,'targets':targets} for kind,targets,txt in groups if re.search(pat,txt)]
        facts[name]={'symbol':symbol,'present_in_file_anywhere':bool(re.search(pat,raw)),'present_in_export_group':bool(places),'present_in_arm64_ios_export_group':any('arm64-ios' in p['targets'] for p in places),'present_in_ios_arm64_family_export_group':any(any(t in ('arm64-ios','arm64e-ios') for t in p['targets']) for p in places),'export_group_targets':places}
    providers[label]={'exists':True,'recognized_export_groups':len(groups),'contains_public_SwiftUICore_reexport_reference':bool(re.search(r'(?:System/Library/Frameworks/|System/Library/PrivateFrameworks/)SwiftUICore\\.framework/SwiftUICore',raw)),'symbols':facts}
# Normalize call ABI facts from our public consumer only.
def splitargs(line,start):
    pos=start;depth=1;last=pos;params=[]
    while pos<len(line):
        c=line[pos]
        if c in '([{<':depth+=1
        elif c in ')]}>':
            depth-=1
            if depth==0:
                if line[last:pos].strip():params.append(line[last:pos])
                return params
        elif c==',' and depth==1:params.append(line[last:pos]);last=pos+1
        pos+=1
    raise ValueError('unbalanced call')
def tf(x):
    m=re.search(r'\{[^}]*\}|<[^>]*>|\[[^\]]*\]|\b(?:ptr|void|i\d+|half|float|double)\b|%[^ ,()]+',x)
    t=m.group() if m else 'unknown'
    if t.startswith(('{','<','[')):t=re.findall(r'\b(?:ptr|i\d+|half|float|double)\b',t)
    elif t.startswith('%'):t='named_type'
    attrs=[a for a in ('sret','byval','inreg','swiftself','swiftasync','swifterror','zeroext','signext','noalias','readonly','nocapture','returned') if re.search(r'\b'+a+r'\b',x)]
    return {'type':t,'attributes':attrs}
ir=(w/'public.ll').read_text();observ={}
for name,sym in calls.items():
    rows=[]
    for line in ir.splitlines():
        if 'swiftcc ' not in line:continue
        mt=re.search(r'@(?:"([^"]+)"|([^\s(]+))\(',line)
        if not mt or (mt.group(1) or mt.group(2))!=sym[1:]:continue
        prefix=line[:mt.start()].rsplit('swiftcc ',1)[1]
        row={'kind':'declare' if line.startswith('declare ') else 'call','return':tf(prefix),'parameters':[tf(x) for x in splitargs(line,mt.end())]}
        if row not in rows:rows.append(row)
    observ[name]={'symbol':sym,'normalized_facts':rows}
linked=[line.strip() for line in (w/'linked.txt').read_text().splitlines() if 'translationPresentation' in line]
write('provider-contract-facts.json',{'scope':'Actual Apple SDK local public expression compile + boolean exact exported symbol lookup. No SDK texts, module/header/source/raw IR or objects exported; not Linux or runtime behavior.','toolchain':(w/'toolchain.txt').read_text().splitlines(),'providers':providers,'public_client_normalized_call_shapes':observ,'actual_weak_overlay_imports':linked,'actual_strict_link':True,'actual_swift_runtime_lookup_names':sorted(set(re.findall(r'@(swift_get(?:OpaqueType(?:Metadata|Conformance)|TypeByMangledNameInContext|GenericMetadata|WitnessTable)2?)\(',ir)))})
assert providers['SwiftUI']['exists'] and providers['SwiftUI']['recognized_export_groups']>0
assert providers['_Translation_SwiftUI']['exists'] and providers['_Translation_SwiftUI']['recognized_export_groups']>0
def public_route_known(name):
    if providers['SwiftUI']['symbols'][name]['present_in_ios_arm64_family_export_group']:return True
    return providers['SwiftUI']['contains_public_SwiftUICore_reexport_reference'] and providers['SwiftUICore']['exists'] and providers['SwiftUICore']['symbols'][name]['present_in_ios_arm64_family_export_group']
assert public_route_known('public_call_frame')
assert public_route_known('public_call_allowsHitTesting')
assert providers['_Translation_SwiftUI']['symbols']['translation_opaque_descriptor']['present_in_ios_arm64_family_export_group']
assert all(observ[x]['normalized_facts'] for x in ('frame','allowsHitTesting','translationPresentation','bindingFactory','hostingAllocatingInit'))
assert len(linked)==2 and all('weak external' in x for x in linked)
