#!/usr/bin/env python3
"""Independent exact older object ledger: no compile, no SDK, no link."""
import collections,hashlib,json,pathlib,struct,subprocess,sys,zipfile,functools
root=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
entries=json.loads(pathlib.Path(sys.argv[3]).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
@functools.lru_cache(maxsize=None)
def readzip(a,digest):
    p=root/(str(a)+'.zip')
    assert sha(p.read_bytes())==digest,a
    z=zipfile.ZipFile(p);assert z.testzip() is None,a
    assert len(z.namelist())==len(set(z.namelist())),a
    return z
party=readzip(18380787334,'602a43c6fe1498bd77774757146c15f2a18fa10df6dd3fd6affd73a2fdfa6b6d')
rows=json.loads(party.read('ordered-target-ledger.json'))
prior=json.loads(party.read('ledger-summary.json'))
assert prior['counts']=={'original':1603,'source-header-port':105,'source-include-port':2,'source-security-port':1,'missing':1359}
assert prior['all_archive_and_inner_object_sha256_checked'] and prior['graph_artifact_id']==18380045030
assert len(rows)==3070==len({x['target'] for x in rows})
ledger={r['target']:r for r in rows}
receipts=prior['receipts'];payload_total=prior['payload_bytes']
assert len(receipts)==33
generated_zip=readzip(18379513942,'095f8916b6df9979df5f238c8402573daa7557f642fb0edaf6654643c1d85aba')
generated={r['outputs']['reflection-cc']['path']:r for r in json.loads(generated_zip.read('shader-results.json'))}
assert len(generated)==68
generated_scope=collections.Counter()
for a,digest,manifest,kind,count,*receipt in entries:
    z=readzip(a,digest)
    if receipt:
        assert len(receipt)==1 and len(receipt[0])==2
        mz=readzip(*receipt[0]);p=json.loads(mz.read(manifest))
    else: p=json.loads(z.read(manifest))
    verified=0;bytes_=0
    for r in p:
        if r['status']!='verified-native-and-raw':continue
        if receipt:
            priorrow=json.loads(z.read('logs/'+r['target']+'.json'))
            for field in ('target','status','source_blob_sha','source_sha256','raw_sha256','native_sha256','raw_bytes','native_bytes'):
                assert priorrow[field]==r[field],(a,r['target'],field)
        t=r['target'];assert t in ledger,(a,t)
        assert ledger[t]['status']=='missing',(a,t,'duplicate')
        if kind=='original-generated':
            assert r['generator_artifact_id']==18379513942
            g=generated['generated/'+r['source']]
            assert g['status']=='pass' and g['git_blob'] and r['source_sha256']==g['outputs']['reflection-cc']['sha256']
            assert r['header_sha256']==g['outputs']['reflection-header']['sha256'] and 'generated/'+r['header']==g['outputs']['reflection-header']['path']
            for k in ('reflection-cc','reflection-header'):
                rec=g['outputs'][k];assert sha(generated_zip.read(rec['path']))==rec['sha256']
            assert r['source_shader_sha256']==g['sha256'] and r['source_shader_entrypoint']==g['entrypoint']
            generated_scope['production' if r['production'] else 'compute-test']+=1
        else:assert r.get('source_blob_sha') and r.get('source_sha256'),(a,t)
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
        if kind not in ('original','original-generated'):assert r.get('canonical_eligible') is False
        if kind in ('source-include-port','source-security-port'):assert r.get('source_ported') is True and r.get('source_ported_sha256')
        verified+=1;bytes_+=len(raw)+len(native)
        ledger[t].update(status=kind,artifact=a,artifact_sha256=digest,source_blob_sha=r.get('source_blob_sha'),source_sha256=r['source_sha256'],raw_sha256=sha(raw),native_sha256=sha(native),raw_bytes=len(raw),native_bytes=len(native),defined_symbols=r.get('defined_symbols'),undefined_symbols=r.get('undefined_symbols'),native_platform='iOS15 ARM64 MH_OBJECT',source_ported_sha256=r.get('source_ported_sha256'))
        if kind=='original-generated': ledger[t].update(generator_artifact_id=r['generator_artifact_id'],source_shader_blob_sha=g['git_blob'],source_shader_sha256=g['sha256'],generated_header_sha256=r['header_sha256'],production=r['production'],actual_metadata_symbols=r.get('actual_metadata_symbols'))
    assert verified==count,(a,verified,count)
    payload_total+=bytes_;receipts.append({'artifact_id':a,'zip_sha256':digest,'manifest':manifest,'kind':kind,'verified_targets':verified,'payload_bytes':bytes_,'manifest_receipt_artifact':receipt[0][0] if receipt else None})
counts=collections.Counter(x['status'] for x in ledger.values())
assert counts=={'original':2244,'original-generated':68,'source-header-port':185,'source-include-port':2,'source-security-port':1,'missing':570},counts
assert generated_scope=={'production':65,'compute-test':3},generated_scope
# Preserve prior storage receipts without any old object hydration. Add only newly
# referenced compressed ZIPs, including actual generated Perfetto config proof.
storage=json.loads(party.read('retention-zip-ledger.json'))
assert sum(r['zip_bytes'] for r in storage)==prior['compressed_referenced_zip_bytes']
oldmeta={r['artifact_id']:r for r in storage}
support={18380787334:'602a43c6fe1498bd77774757146c15f2a18fa10df6dd3fd6affd73a2fdfa6b6d'}
new_ids={r[0]:r[1] for r in entries};assert not set(new_ids)&set(support) and not set(new_ids)&set(oldmeta)
new_ids.update(support)
for a,digest in sorted(new_ids.items()):
 meta=json.loads((root/(str(a)+'.meta.json')).read_text())
 assert meta['id']==a and not meta['expired'] and meta['digest']=='sha256:'+digest
 if (root/(str(a)+'.zip')).exists():assert (root/(str(a)+'.zip')).stat().st_size==meta['size_in_bytes']
 storage.append({'artifact_id':a,'zip_sha256':digest,'zip_bytes':meta['size_in_bytes'],'expires_at':meta['expires_at'],'kind':'candidate' if a not in support else 'support'})
assert len(storage)==len({r['artifact_id'] for r in storage})
zip_bytes=sum(r['zip_bytes'] for r in storage)
assert zip_bytes<=600000000,zip_bytes
(out/'retention-zip-ledger.json').write_text(json.dumps(storage,indent=2)+'\n')
(out/'ordered-target-ledger.json').write_text(json.dumps(list(ledger.values()),sort_keys=True,indent=2)+'\n')
summary={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','graph_artifact_id':18380045030,'counts':dict(counts),'exact_ordinary_original_native_candidates':counts['original'],'exact_generated_original_native_candidates':counts['original-generated'],'exact_total_original_native_candidates':counts['original']+counts['original-generated'],'generated_scope':dict(generated_scope),'modified_source_header_candidates':counts['source-header-port'],'modified_source_include_candidates':counts['source-include-port'],'modified_source_security_candidates':counts['source-security-port'],'previous_ledger_artifact_id':18380787334,'previous_payloads_not_rehydrated':True,'compressed_referenced_zip_bytes':zip_bytes,'compressed_zip_cap_bytes':600000000,'expanded_payload_bytes_not_zip_size':payload_total,'separate_swift_source_candidates_not_credited':[18379281297,18379815768,18381076084],'connection_candidate_latest_standard_cast':18381076084,'separate_shader_source_evidence_not_credited':18379513942,'payload_bytes':payload_total,'receipts':receipts,'all_archive_and_inner_object_sha256_checked':True,'strict_linked':False,'framework_created':False,'device_runtime_verified':False}
(out/'ledger-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
