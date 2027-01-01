#!/usr/bin/env python3
"""Offline proof for the exact 999-slot strict candidate, not a generic runtime validator."""
import hashlib, json, re, struct, sys, zipfile
from collections import Counter
H=lambda b:hashlib.sha256(b).hexdigest()
def read(path,ziphash,stem,binhash):
    raw=open(path,'rb').read();assert H(raw)==ziphash
    import io
    z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip() is None
    b=z.read(stem+'.dylib');assert H(b)==binhash
    return z,b,z.read(stem+'.map').decode()
def map_symbols(m):
    rows=[]
    for l in m.splitlines():
        x=re.match(r'(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+\[\s*\d+\]\s+(.*)$',l)
        if x:rows.append((int(x[1],16),int(x[2],16),x[3]))
    return sorted(rows)
def word(b,p):return struct.unpack_from('<I',b,p)[0]
def shader_refs(b,rows,size):
    targets={a:n for a,s,n in rows if re.fullmatch(r'_impeller_(entity|modern|framebuffer_blend)_shaders_(data|length)',n)}
    pages={a&~4095 for a in targets}; refs=[];direct=[]
    for p in range(16384,16384+size-24,4):
        w=word(b,p);n=((w>>5)&0x7ffff)<<2|((w>>29)&3);n=n-(1<<21) if n&(1<<20) else n
        if w&0x9f000000==0x10000000 and p+n in targets:direct.append([p,targets[p+n]])
        if w&0x9f000000!=0x90000000:continue
        r=w&31;pg=(p&~4095)+(n<<12)
        if pg not in pages:continue
        for i in range(1,7):
            q=word(b,p+i*4)
            if q&0x7f000000==0x11000000 and (q>>5)&31==r:offset=((q>>10)&4095)<<(12 if q&(1<<22) else 0)
            elif q&0xffc00000 in (0xb9400000,0xf9400000) and (q>>5)&31==r:offset=((q>>10)&4095)*(4 if q&0xffc00000==0xb9400000 else 8)
            else:continue
            if pg+offset in targets:refs.append([p,p+i*4,targets[pg+offset]])
    assert not direct
    return targets,refs
native_zip,native,nmap=read(sys.argv[1],'ae7be11dc8350bcc1ecf786d08f799d45f3ec23ac7b61d2a7ec4249acb2fdadf','release-only-native-control','1eed45cac5bf9c7457d28ce722790cef56923da461f4b36f39e07ab78fa0193a')
mixed_zip,mixed,mmap=read(sys.argv[2],'8df0a9f4cd41409d239ae91d6f67962bd74a1d2d5edb302353e9378c556dac0e','release-only-broader-mixed-lto','789665cdb1fcb95bbb0f12a97d026ec82cd68dd3a4453d30fdc0be717320b06a')
nr,mr=map_symbols(nmap),map_symbols(mmap)
nt,nrefs=shader_refs(native,nr,7849056);mt,mrefs=shader_refs(mixed,mr,7748324)
expected={
 'entity':(231339,'4ac23e7de2dc4e55df8d636cce015c826baef497b910a87bbc1cc1b42da9b33f'),
 'modern':(20105,'e94fe523376434cc27e5344252f07af2c7fadd6989aa369d8dcbd24a6246b919'),
 'framebuffer_blend':(10996,'245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f')}
assert len(nt)==6 and len(mt)==3 and len(nrefs)==12 and len(mrefs)==6
for k,(size,h) in expected.items():
    data=f'_impeller_{k}_shaders_data';length=f'_impeller_{k}_shaders_length'
    for targets,b in ((nt,native),(mt,mixed)):
        a=next(a for a,n in targets.items() if n==data);assert H(b[a:a+size])==h
    a=next(a for a,n in nt.items() if n==length);assert struct.unpack_from('<Q',native,a)[0]==size
    assert sum(r[2]==data for r in nrefs)==sum(r[2]==length for r in nrefs)==sum(r[2]==data for r in mrefs)==2
calls=[(0x6f9e5c,'entity',0x6f9e70),(0x6f9e80,'modern',0x6f9e90),(0x6f9ea8,'framebuffer_blend',0x6f9eb8),(0x6ffad0,'entity',0x6ffae4),(0x6ffaf4,'modern',0x6ffb04),(0x6ffb1c,'framebuffer_blend',0x6ffb2c)]
facts=[]
for p,k,call in calls:
    name=f'_impeller_{k}_shaders_data';assert [p,p+4,name] in mrefs
    assert word(mixed,p)&31==word(mixed,p+4)&31==1
    assert word(mixed,p+4)&0xffc003ff==0x91000021
    mov=word(mixed,p+12);assert mov&0x7f80001f==0x52800002
    value=((mov>>5)&65535)<<(((mov>>21)&3)*16)
    if call==p+20:
        w=word(mixed,p+16);assert w&0x7f80001f==0x72800002
        shift=((w>>21)&3)*16;value=(value&~(65535<<shift))|(((w>>5)&65535)<<shift)
    else:assert call==p+16
    assert value==expected[k][0]
    w=word(mixed,call);assert w&0xfc000000==0x94000000
    d=w&0x3ffffff;d=(d-(1<<26)) if d&(1<<25) else d;assert call+d*4==0x6fa404
    facts.append({'data':name,'adrp_pc':hex(p),'add_pc':hex(p+4),'length':value,'call_pc':hex(call),'callee':'0x6fa404','instructions':[hex(word(mixed,a)) for a in range(p,call+4,4)]})
assert word(mixed,0x6fa414)==0xaa0203f3 and word(mixed,0x6fa418)==0xaa0103f4 and word(mixed,0x6fa440)==0xa9024c14
assert any(a==0x6fa404 and 'NonOwnedMapping' in n and 'allocate_shared' in n for a,s,n in mr)
# Measured one removed import is exactly a native direct branch to local libjpeg default error callback's exit stub.
exitrefs=[]
for p in range(16384,16384+7849056,4):
    w=word(native,p)
    if w&0x7c000000!=0x14000000:continue
    d=w&0x3ffffff;d=(d-(1<<26)) if d&(1<<25) else d
    if p+d*4==0x782124:exitrefs.append(p)
assert exitrefs==[0x7474e0] and any(a==0x7474b8 and n=='_error_exit' for a,s,n in nr)
assert '[3021] obj/flutter/third_party/libjpeg-turbo/libjpeg.a(libjpeg.jerror.o)' in nmap
assert any(n=='_jpeg_std_error' for a,s,n in nr) and not any(n in ('_exit','_error_exit','_jpeg_std_error') for a,s,n in mr)
m=json.loads(mixed_zip.read('release-only-broader-mixed-lto.candidate-macho.json'))
r=json.loads(mixed_zip.read('result.json'))
assert r['mixed_strict_link_exit_zero'] and not r['mixed_structural_validation_pass'] and r['bounded_mixed']['exit_code']==0 and not r['bounded_mixed']['actual_unique_undefined'] and not r['bounded_mixed']['actual_other_error_lines'] and r['bounded_mixed']['controlled_limit'] is None
assert m['native_candidate_structural_core_ok'] and m['actual_export_count']==567 and not m['required_public_exports_missing'] and m['actual_dynamic_import_count']==930 and m['actual_weak_dynamic_import_count']==9 and not m['dynamic_lookup_import_present']
assert m['native_baseline_export_delta']=={'added':[],'removed':[]} and m['native_baseline_import_delta']=={'added':[],'removed':[['_exit','/usr/lib/libSystem.B.dylib',1,False]]}
assert all(v['actual_payload_hash_match'] and not v['linked_length_symbol_matches'] and v['method']=='actual_linked_nlist_section_address' for v in m['native_embedded_shader_payload_receipts'].values() if not v['test_only'])
print(json.dumps({'exact_999_static_semantic_gate':True,'old_named_length_gate_failed':True,'no_runtime_claim':True,'native_direct_data_and_length_xrefs':nrefs,'mixed_direct_data_xrefs':mrefs,'all_six_constant_lengths_stored_by_actual_callee':facts,'sole_removed_import_native_direct_ref':hex(exitrefs[0]),'exact_public_abi_exports':567,'required_abi':57,'actual_dynamic_imports':930,'actual_weak_imports':9,'guarded_elapsed_seconds':r['bounded_mixed']['elapsed_seconds'],'maxrss_kib':r['bounded_mixed']['time_v_maximum_rss_kib']},sort_keys=True,indent=2))
