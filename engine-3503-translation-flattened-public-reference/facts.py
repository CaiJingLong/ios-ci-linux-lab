#!/usr/bin/env python3
# Facts only; no emitted object, dylib, source/SDK or raw IR output.
import pathlib,struct,json,sys,re
mode,w,out,exit_code=sys.argv[1:];w=pathlib.Path(w);out=pathlib.Path(out)
def read(p):return (w/p).read_text(errors='replace')
def write(n,x):(out/n).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
if mode=='failure':
    errors={f.name:[re.sub(r'/(?:Applications|Users)/[^ ]+','<runner-path>',l)[:300] for l in f.read_text(errors='replace').splitlines() if 'error:' in l][:10] for f in w.glob('*.log')}
    write('failure.json',{'exit':int(exit_code),'errors':errors,'completed_profiles':[x.stem.removesuffix('-ok') for x in w.glob('*-ok')],'no_raw_artifacts_uploaded':True})
    sys.exit(0)
def macho(p):
    b=p.read_bytes(); magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack_from('<8I',b)
    assert magic==0xfeedfacf and cpu==0x100000c
    pos=32;sec={};loads=[];ver=[]
    for _ in range(ncmd):
        c,n=struct.unpack_from('<II',b,pos); assert n>=8 and pos+n<=32+sz
        if c==0x32:ver.append(struct.unpack_from('<III',b,pos+8))
        if c==0x19:
            for j in range(struct.unpack_from('<I',b,pos+64)[0]):
                q=pos+72+80*j; sect=b[q:q+16].rstrip(b'\0').decode(); size=struct.unpack_from('<Q',b,q+40)[0]
                if sect.startswith('__swift5_'):sec[sect]=size
        if c in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
            off=struct.unpack_from('<I',b,pos+8)[0]; name=b[pos+off:pos+n].split(b'\0',1)[0].decode()
            if 'SwiftUI' in name or 'Translation' in name:loads.append({'library':name,'weak_load':c==0x80000018})
        pos+=n
    return {'file_type':typ,'platform':ver,'swift_reflection_section_bytes':sec,'provider_loads':loads}
res={'scope':'Self-authored public API consumer, actual Apple-local compile/link only. No Apple SDK/modules/headers/objects/dylibs/IR exported. Not runtime or pure Linux build.','toolchain':read('toolchain.txt').splitlines(),'profiles':{}}
for s in ('ORIGINAL','FLATTENED','ERASED'):
    for o in ('Onone','Osize'):
        p=s+'-'+o
        us=sorted(set(l.strip().split()[-1] for l in read(p+'-u.txt').splitlines() if l.strip() and ('SwiftUI' in l or 'Translation' in l) and 'PublicTreeReference' not in l))
        own=[l.strip() for l in read(p+'-demangled.txt').splitlines() if 'ReferenceView' in l]
        own_witness=[l for l in own if 'protocol witness' in l or 'protocol conformance' in l or 'associated type' in l]
        linked=[l.strip() for l in read(p+'-linked-u.txt').splitlines() if 'translationPresentation' in l]
        res['profiles'][p]={'count':len(us),'provider_imports':us,'actual_linked_overlay_imports':linked,'own_reference_view_defined_symbols':own,'own_reference_view_witness_or_conformance_symbols':own_witness,'object':macho(w/(p+'.o')),'linked':macho(w/(p+'.dylib')),'actual_strict_link':(w/(p+'-ok')).exists()}
for s in ('FLATTENED','ERASED'):
    for o in ('Onone','Osize'):
        x=res['profiles'][s+'-'+o];orig=res['profiles']['ORIGINAL-'+o]
        x['added_provider_imports_vs_original']=sorted(set(x['provider_imports'])-set(orig['provider_imports']))
        x['removed_provider_imports_vs_original']=sorted(set(orig['provider_imports'])-set(x['provider_imports']))
        x['custom_reference_view_symbol_eliminated']=bool(orig['own_reference_view_defined_symbols']) and not x['own_reference_view_defined_symbols']
write('flattened-public-reference-facts.json',res)
assert all(x['actual_strict_link'] for x in res['profiles'].values())
assert all(len(x['actual_linked_overlay_imports'])==2 and all('weak external' in y for y in x['actual_linked_overlay_imports']) for x in res['profiles'].values())
for s in ('FLATTENED','ERASED'):
    for o in ('Onone','Osize'):
        assert res['profiles'][s+'-'+o]['custom_reference_view_symbol_eliminated'],(s,o)
