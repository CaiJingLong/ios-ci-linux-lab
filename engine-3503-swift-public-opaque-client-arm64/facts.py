#!/usr/bin/env python3
import pathlib,json,sys,hashlib,re
w,out=map(pathlib.Path,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def undefined(p):return {l.strip().split()[-1] for l in p.read_text().splitlines() if l.strip()}
def own_flags(ir):
    # Actual direct runtime API call declarations/calls; no provider private type definitions copied.
    runtime=sorted(set(re.findall(r'@(?:")?(swift_getOpaqueType(?:Metadata|Conformance)2?|swift_getTypeByMangledNameInContext2?)(?:")?\(',ir)))
    return {'actual_opaque_runtime_functions':runtime,
            'private_nominal_name_occurrences':{x:ir.count(x) for x in ['HiddenSeed','HiddenLayer','PayloadToken']}}
interface=(w/'public/LabOpaquePublic.swiftinterface').read_text()
assert 'some LabOpaquePublic.Node' in interface or 'some LabOpaquePublic::Node' in interface
assert not any(x in interface for x in ('HiddenSeed','HiddenLayer','PayloadToken'))
assert len(re.findall(r'->\s*some\s+',interface))==2
res={'scope':'Self-owned synthetic provider+public declaration-only client, real ARM64 runtime; no Apple module, SDK, names or code', 'public_interface_sha256':sha(w/'public/LabOpaquePublic.swiftinterface'),'public_interface_has_no_hidden_nominal_types':True,'public_opaque_result_declarations':2,'profiles':{},'negative_public_declaration_removed_compile_rejected':(out/'negative-compile-rejected').is_file(),'negative_provider_absent_link_rejected':(out/'negative-link-rejected').is_file()}
for opt in ['Onone','Osize']:
    data={}
    for mode in ['reference','public']:
        p=mode+'-'+opt
        u=undefined(out/(p+'-undefined.txt'))
        # Compiler-produced importing client must refer to actual opaque descriptor symbols of both public factories.
        opaque=sorted(x for x in u if x.endswith('QOMQ'))
        # Swift name compression can shorten makeSeed/decorate, so the exact provider descriptor spelling comes from nm.
        assert len(opaque)>=2, (p,opaque)
        assert any('decorate' in x for x in opaque) and (any('makeSeed' in x for x in opaque) or any('make' in x for x in opaque)),(p,opaque)
        assert not any(x in s for s in u for x in ['HiddenSeed','HiddenLayer','PayloadToken'])
        assert any('Hosting' in x for x in u)
        val=own_flags((w/(p+'.ll')).read_text())
        assert any('swift_getOpaqueTypeMetadata' in x or 'swift_getTypeByMangledNameInContext' in x for x in val['actual_opaque_runtime_functions'])
        assert any('swift_getOpaqueTypeConformance' in x for x in val['actual_opaque_runtime_functions'])
        assert not any(val['private_nominal_name_occurrences'].values())
        runtime=(out/(p+'-runtime.log')).read_text().strip()
        assert runtime=='VALUE=85 CALLBACK=1 CREATED=1 DESTROYED=1'
        data[mode]={'actual_undefined':sorted(u),'actual_opaque_descriptors':opaque,'actual_opaque_ir_facts':val,'runtime':runtime,'object_sha256':sha(w/(p+'.o'))}
    data['exact_undefined_names_match']=data['reference']['actual_undefined']==data['public']['actual_undefined']
    data['exact_opaque_descriptor_names_match']=data['reference']['actual_opaque_descriptors']==data['public']['actual_opaque_descriptors']
    assert data['exact_undefined_names_match'] and data['exact_opaque_descriptor_names_match'],opt
    res['profiles'][opt]=data
assert res['negative_public_declaration_removed_compile_rejected'] and res['negative_provider_absent_link_rejected']
(out/'facts.json').write_text(json.dumps(res,indent=2)+'\n')
print('BOTH_PUBLIC_OPAQUE_RESULTS_AND_REAL_GENERIC_HOSTING_FLOW_VERIFIED')
