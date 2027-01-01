#!/usr/bin/env python3
"""Verify the prior retained ZIP and reconstruct manifest of actual verified rows only."""
import pathlib,sys,hashlib,json,zipfile,struct,shlex,collections
zip_path,plan,out=map(pathlib.Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
h=lambda b:hashlib.sha256(b).hexdigest()
b=zip_path.read_bytes();assert len(b)==29535677 and h(b)=='72bd551546cc96cb7bf126ec0fc24c03bca97739fc73709d3f07577f3a7e34c2'
rows=json.loads((plan/'ordered-link-object-census.json').read_text())
order=[r['target'] for r in rows if r['scope']=='device-object' and str(pathlib.PurePosixPath(r['target']).parent) in ('obj/flutter/impeller/entity','obj/flutter/impeller/entity/contents','obj/flutter/impeller/entity/contents/filters/inputs')]
assert len(order)==40
commands={}
for line in (plan/'ninja-commands.txt').read_text().splitlines():
    a=shlex.split(line)
    if '-c' in a and '-o' in a and a[a.index('-o')+1] in order:commands[a[a.index('-o')+1]]=a
assert len(commands)==40
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None
    logs=[n for n in z.namelist() if n.startswith('logs/obj/flutter/impeller/entity/') and n.endswith('.o.json')]
    p=[json.loads(z.read(n)) for n in logs];assert len(p)==40 and all(x['status']=='verified-native-and-raw' for x in p)
    by={x['target']:x for x in p};assert set(by)==set(order)
    for t in order:
        r=by[t];assert r['historical_driver']==commands[t] and r['path_only_rebase']
        assert all(r[k]==0 for k in ('cc1-proof_exit','compile_exit','ir-attestation_exit','native-lower_exit'))
        raw=z.read('raw/'+t);native=z.read('native/'+t)
        assert h(raw)==r['raw_sha256'] and h(native)==r['native_sha256'] and len(raw)==r['raw_bytes'] and len(native)==r['native_bytes']
        assert r['raw_kind']=='llvm-bitcode-ios-arm64-min15' and raw[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b')
        assert struct.unpack_from('<II',native)==(0xfeedfacf,0x100000c) and struct.unpack_from('<I',native,12)[0]==1
        off=32;plat=[]
        for _ in range(struct.unpack_from('<I',native,16)[0]):
            cmd,sz=struct.unpack_from('<II',native,off);assert sz>=8 and off+sz<=len(native)
            if cmd==0x32:plat.append(struct.unpack_from('<II',native,off+8))
            off+=sz
        assert plat==[(2,0xf0000)]
    raw_total=sum(x['raw_bytes'] for x in p);native_total=sum(x['native_bytes'] for x in p)
    assert raw_total==68634400 and native_total==54186200
    assert sum(n.startswith('raw/') and n.endswith('.o') for n in z.namelist())==40
    assert sum(n.startswith('native/') and n.endswith('.o') for n in z.namelist())==40
    generated=json.loads(z.read('generated-inputs.json'));assert len(generated['inputs'])==70
    assert 'AssertionError: 122820600' in z.read('probe.log').decode()
summary={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','graph_artifact_id':18380045030,'graph_artifact_sha256':'5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e','compiler_revision':'80743bd43fd5b38fedc503308e7a652e23d3ec93','source_payload_artifact_id':18380906229,'source_payload_zip_sha256':'72bd551546cc96cb7bf126ec0fc24c03bca97739fc73709d3f07577f3a7e34c2','source_payload_zip_bytes':29535677,'source_payload_run_id':53087326199,'source_payload_head':'f3f7455d30f02b10cacde0deea49a3f2f24e8247','target_count':40,'counts':{'verified-native-and-raw':40},'retained_payload_bytes':raw_total+native_total,'raw_bytes':raw_total,'native_bytes':native_total,'verified_original_order':order,'generated_input_receipt':generated,'original_job_failed_only_postcompile_uncompressed_cap':True,'original_cap':120000000,'payload_sha_readback_verified':True,'new_compilation_performed':False,'new_payload_copy_uploaded':False,'actual_system_framework_link':False,'device_runtime_verified':False}
(out/'entity-first-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
(out/'entity-first-provenance.json').write_text(json.dumps([by[t] for t in order],indent=2)+'\n')
print('PRIOR_40_ACTUAL_ARTIFACT_ONLY_RECEIPT',json.dumps({k:v for k,v in summary.items() if k not in ('generated_input_receipt','verified_original_order')}),flush=True)
