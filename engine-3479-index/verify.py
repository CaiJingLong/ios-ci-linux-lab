#!/usr/bin/env python3
"""Independent exact older object ledger: no compile, no SDK, no link."""
import collections,hashlib,json,pathlib,struct,subprocess,sys,zipfile
root=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
entries=json.loads(pathlib.Path(sys.argv[3]).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def readzip(a,digest):
    p=root/(str(a)+'.zip')
    assert sha(p.read_bytes())==digest,a
    z=zipfile.ZipFile(p);assert z.testzip() is None,a
    assert len(z.namelist())==len(set(z.namelist())),a
    return z
party=readzip(18380045030,'5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e')
rows=json.loads(party.read('ordered-link-object-census.json'))
assert len(rows)==3070==len({x['target'] for x in rows})
ledger={r['target']:{'target':r['target'],'rule':r['rule'],'scope':r['scope'],'status':'missing','source_inputs':r['original_inputs']} for r in rows}
assert len(ledger)==3070
receipts=[];payload_total=0
for a,digest,manifest,kind,count in entries:
    z=readzip(a,digest);p=json.loads(z.read(manifest));verified=0;bytes_=0
    for r in p:
        if r['status']!='verified-native-and-raw':continue
        t=r['target'];assert t in ledger,(a,t)
        assert ledger[t]['status']=='missing',(a,t,'duplicate')
        assert r.get('source_blob_sha') and r.get('source_sha256'),(a,t)
        raw=z.read('raw/'+t);native=z.read('native/'+t)
        for b,k in ((raw,'raw'),(native,'native')):
            assert sha(b)==r[k+'_sha256'] and len(b)==r[k+'_bytes'],(a,t,k)
        assert native[:4]==b'\xcf\xfa\xed\xfe' and struct.unpack_from('<I',native,4)[0]==0x0100000c and struct.unpack_from('<I',native,12)[0]==1,(a,t)
        ncmd=struct.unpack_from('<I',native,16)[0];off=32;build=[]
        for _ in range(ncmd):
            cmd,size=struct.unpack_from('<II',native,off);assert size>=8 and off+size<=len(native)
            if cmd==0x32:build.append(struct.unpack_from('<II',native,off+8))
            off+=size
        assert build==[(2,0xf0000)],(a,t,build)
        if kind=='source-header-port':assert r.get('canonical_eligible') is False
        verified+=1;bytes_+=len(raw)+len(native)
        ledger[t].update(status=kind,artifact=a,artifact_sha256=digest,source_blob_sha=r['source_blob_sha'],source_sha256=r['source_sha256'],raw_sha256=sha(raw),native_sha256=sha(native),raw_bytes=len(raw),native_bytes=len(native),defined_symbols=r.get('defined_symbols'),undefined_symbols=r.get('undefined_symbols'),native_platform='iOS15 ARM64 MH_OBJECT')
    assert verified==count,(a,verified,count)
    payload_total+=bytes_;receipts.append({'artifact_id':a,'zip_sha256':digest,'manifest':manifest,'kind':kind,'verified_targets':verified,'payload_bytes':bytes_})
counts=collections.Counter(x['status'] for x in ledger.values())
assert counts=={'original':765,'source-header-port':43,'missing':2262},counts
assert payload_total<600000000,payload_total
(out/'ordered-target-ledger.json').write_text(json.dumps(list(ledger.values()),sort_keys=True,indent=2)+'\n')
summary={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','graph_artifact_id':18380045030,'counts':dict(counts),'exact_ordinary_original_native_candidates':counts['original'],'modified_source_header_candidates':counts['source-header-port'],'separate_swift_source_candidates_not_credited':[18379281297,18379815768],'separate_shader_source_evidence_not_credited':18379513942,'payload_bytes':payload_total,'receipts':receipts,'all_archive_and_inner_object_sha256_checked':True,'strict_linked':False,'framework_created':False,'device_runtime_verified':False}
(out/'ledger-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
