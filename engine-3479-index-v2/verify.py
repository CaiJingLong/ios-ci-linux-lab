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
party=readzip(18379239458,'5906c3a49a21cf0ccb4bd28a5597a2cf31c842a76e0cb800facccf3ae92be9bf')
rows=json.loads(party.read('ordered-target-ledger.json'))
prior=json.loads(party.read('ledger-summary.json'))
assert prior['counts']=={'original':765,'source-header-port':43,'missing':2262}
assert prior['all_archive_and_inner_object_sha256_checked'] and prior['graph_artifact_id']==18380045030
assert len(rows)==3070==len({x['target'] for x in rows})
ledger={r['target']:r for r in rows}
receipts=prior['receipts'];payload_total=prior['payload_bytes']
assert len(receipts)==12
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
        if kind!='original':assert r.get('canonical_eligible') is False
        if kind=='source-include-port':assert r.get('source_ported') is True and r.get('source_ported_sha256')
        verified+=1;bytes_+=len(raw)+len(native)
        ledger[t].update(status=kind,artifact=a,artifact_sha256=digest,source_blob_sha=r['source_blob_sha'],source_sha256=r['source_sha256'],raw_sha256=sha(raw),native_sha256=sha(native),raw_bytes=len(raw),native_bytes=len(native),defined_symbols=r.get('defined_symbols'),undefined_symbols=r.get('undefined_symbols'),native_platform='iOS15 ARM64 MH_OBJECT',source_ported_sha256=r.get('source_ported_sha256'))
    assert verified==count,(a,verified,count)
    payload_total+=bytes_;receipts.append({'artifact_id':a,'zip_sha256':digest,'manifest':manifest,'kind':kind,'verified_targets':verified,'payload_bytes':bytes_})
counts=collections.Counter(x['status'] for x in ledger.values())
assert counts=={'original':1104,'source-header-port':51,'source-include-port':2,'missing':1913},counts
# The cap is on compressed, referenced retained ZIPs, not simultaneous raw+native expansion.
# Count each input ZIP only once; include supporting graph, Swift, shader/header evidence and prior index.
support={
18380045030:'5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e',
18379239458:'5906c3a49a21cf0ccb4bd28a5597a2cf31c842a76e0cb800facccf3ae92be9bf',
18379281297:'78fc46dfae5a0b8313b95bae0482af0b6af146b577c617b2ebf432eec664f1cd',
18379815768:'dfff7679f752e5e0a88b5a5eb1d9d4b3d035f23a0c103f13b7004b6f136e54ba',
18379513942:'095f8916b6df9979df5f238c8402573daa7557f642fb0edaf6654643c1d85aba',
18380371683:'1e54900e4c22825e8ece99281d8f19f422f991366a76ef5fe19fd18ea9160b27',
18379498573:'35b045b2c3e067a040d4086fde20bf9cb1441958696a22707e2d79a9423bd2e2'
}
all_ids={r['artifact_id']:r['zip_sha256'] for r in receipts};assert not set(all_ids)&set(support)
all_ids.update(support)
storage=[]
for a,digest in sorted(all_ids.items()):
 meta=json.loads((root/(str(a)+'.meta.json')).read_text())
 assert meta['id']==a and not meta['expired'] and meta['digest']=='sha256:'+digest
 if (root/(str(a)+'.zip')).exists():assert (root/(str(a)+'.zip')).stat().st_size==meta['size_in_bytes']
 storage.append({'artifact_id':a,'zip_sha256':digest,'zip_bytes':meta['size_in_bytes'],'expires_at':meta['expires_at'],'kind':'candidate' if a not in support else 'support'})
zip_bytes=sum(r['zip_bytes'] for r in storage)
assert zip_bytes<=600000000,zip_bytes
(out/'retention-zip-ledger.json').write_text(json.dumps(storage,indent=2)+'\n')
(out/'ordered-target-ledger.json').write_text(json.dumps(list(ledger.values()),sort_keys=True,indent=2)+'\n')
summary={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','graph_artifact_id':18380045030,'counts':dict(counts),'exact_ordinary_original_native_candidates':counts['original'],'modified_source_header_candidates':counts['source-header-port'],'modified_source_include_candidates':counts['source-include-port'],'previous_ledger_artifact_id':18379239458,'previous_payloads_not_rehydrated':True,'compressed_referenced_zip_bytes':zip_bytes,'compressed_zip_cap_bytes':600000000,'expanded_payload_bytes_not_zip_size':payload_total,'separate_swift_source_candidates_not_credited':[18379281297,18379815768],'separate_shader_source_evidence_not_credited':18379513942,'payload_bytes':payload_total,'receipts':receipts,'all_archive_and_inner_object_sha256_checked':True,'strict_linked':False,'framework_created':False,'device_runtime_verified':False}
(out/'ledger-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
