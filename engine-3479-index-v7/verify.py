#!/usr/bin/env python3
"""Independent exact older object ledger: no compile, no SDK, no link."""
import collections,hashlib,json,pathlib,struct,subprocess,sys,zipfile,functools,io,tarfile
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
party=readzip(18380919658,'6bfcd06f57dcc2cc958097c766744b308b1807c3c206573f911b5b394a761c7a')
rows=json.loads(party.read('ordered-target-ledger.json'))
prior=json.loads(party.read('ledger-summary.json'))
assert prior['counts']=={'original':2376,'original-generated':68,'source-header-port':244,'source-include-port':2,'source-security-port':1,'missing':379}
assert prior['all_archive_and_inner_object_sha256_checked'] and prior['graph_artifact_id']==18380045030
assert len(rows)==3070==len({x['target'] for x in rows})
ledger={r['target']:r for r in rows}
receipts=prior['receipts'];payload_total=prior['payload_bytes']
assert len(receipts)==59
generated_scope=collections.Counter(prior.get('generated_scope',{}))
# Packed new batches retain BOTH exact raw and native bits. Outer ZIP CRC,
# inner compressed container SHA, decompressed tar SHA and every actual
# member (including any withheld diagnostics) are independently checked.
def packed_archive(z,p):
    if 'packed-payload-receipt.json' not in z.namelist():
        assert not any(r.get('payload_layout')=='tar.zst' for r in p)
        return None,None
    receipt=json.loads(z.read('packed-payload-receipt.json'))
    name=receipt['container'];assert name=='verified-payloads.tar.zst'
    assert receipt['all_inner_members_verified'] and not receipt['prior_artifacts_modified']
    compressed=z.read(name);assert sha(compressed)==receipt['container_sha256']
    assert not any(n.startswith(('raw/','native/')) for n in z.namelist())
    tar=subprocess.run(['zstd','-q','-d','-c'],input=compressed,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180,check=True).stdout
    assert sha(tar)==receipt['tar_sha256']
    t=tarfile.open(fileobj=io.BytesIO(tar),mode='r:')
    expected=receipt['members'];assert len(expected)==len({m['path'] for m in expected})
    members=t.getmembers();assert [m.name for m in members]==[m['path'] for m in expected] and all(m.isfile() for m in members)
    mapping={r['target']:r for r in p}
    for m in expected:
        path=m['path'];k,target=path.split('/',1);assert k in ('raw','native') and target in mapping
        data=t.extractfile(path).read();r=mapping[target]
        assert sha(data)==m['sha256']==r[k+'_sha256'] and len(data)==m['bytes']==r[k+'_bytes'] and m['status']==r['status']
        assert r['payload_layout']=='tar.zst' and r['payload_container']==name and k in r['retained_payload_kinds']
    return t,{'payload_layout':'tar.zst','container_sha256':receipt['container_sha256'],'tar_sha256':receipt['tar_sha256'],'packed_payload_bytes':len(compressed),'packed_members':len(expected)}
for a,digest,manifest,kind,count,*receipt in entries:
    z=readzip(a,digest)
    if receipt:
        assert len(receipt)==1 and len(receipt[0])==2
        mz=readzip(*receipt[0]);p=json.loads(mz.read(manifest))
    else: p=json.loads(z.read(manifest))
    verified=0;bytes_=0
    tarchive,pack_info=packed_archive(z,p)
    for r in p:
        if r['status']!=('verified-modified-dependency-native-and-raw' if kind=='source-dependency-port' else 'verified-native-and-raw'):continue
        if receipt:
            priorrow=json.loads(z.read('logs/'+r['target']+'.json'))
            for field in ('target','status','source_blob_sha','source_sha256','raw_sha256','native_sha256','raw_bytes','native_bytes'):
                assert priorrow[field]==r[field],(a,r['target'],field)
        t=r['target'];assert t in ledger,(a,t)
        assert ledger[t]['status']=='missing',(a,t,'duplicate')
        assert kind!='original-generated',"new generated input proof requires explicit generator receipt"
        assert r.get('source_blob_sha') and r.get('source_sha256'),(a,t)
        raw=tarchive.extractfile('raw/'+t).read() if tarchive else z.read('raw/'+t)
        native=tarchive.extractfile('native/'+t).read() if tarchive else z.read('native/'+t)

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
        if kind=='source-dependency-port':assert r.get('dependency_header_modified') and r.get('original_dependency_header_git_blob') and r.get('modified_dependency_header_git_blob') and r.get('abi_equivalence_proof_sha256')
        verified+=1;bytes_+=len(raw)+len(native)
        ledger[t].update(status=kind,artifact=a,artifact_sha256=digest,source_blob_sha=r.get('source_blob_sha'),source_sha256=r['source_sha256'],raw_sha256=sha(raw),native_sha256=sha(native),raw_bytes=len(raw),native_bytes=len(native),defined_symbols=r.get('defined_symbols'),undefined_symbols=r.get('undefined_symbols'),native_platform='iOS15 ARM64 MH_OBJECT',source_ported_sha256=r.get('source_ported_sha256'),dependency_patch_sha256=r.get('dependency_patch_sha256'),abi_equivalence_proof_sha256=r.get('abi_equivalence_proof_sha256'),payload_layout='tar.zst' if tarchive else 'direct-zip-members',payload_container='verified-payloads.tar.zst' if tarchive else None)
    assert verified==count,(a,verified,count)
    if tarchive:tarchive.close()
    payload_total+=bytes_;receipts.append({'artifact_id':a,'zip_sha256':digest,'manifest':manifest,'kind':kind,'verified_targets':verified,'payload_bytes':bytes_,'manifest_receipt_artifact':receipt[0][0] if receipt else None,'packed_receipt':pack_info})
counts=collections.Counter(x['status'] for x in ledger.values())
assert counts=={'original':2379,'original-generated':68,'source-header-port':244,'source-include-port':2,'source-security-port':1,'source-dependency-port':1,'missing':375},counts
assert generated_scope=={'production':65,'compute-test':3},generated_scope
# Preserve prior storage receipts without any old object hydration. Add only newly
# referenced compressed ZIPs, including actual generated Perfetto config proof.
storage=json.loads(party.read('retention-zip-ledger.json'))
assert sum(r['zip_bytes'] for r in storage)==prior['compressed_referenced_zip_bytes']
oldmeta={r['artifact_id']:r for r in storage}
support={18380919658:'6bfcd06f57dcc2cc958097c766744b308b1807c3c206573f911b5b394a761c7a',18382007538:'5dac207990363f3348819c2bfa89bd046eb3fd093b264048a273b3c653aab80b'}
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
summary={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','graph_artifact_id':18380045030,'counts':dict(counts),'exact_ordinary_original_native_candidates':counts['original'],'exact_generated_original_native_candidates':counts['original-generated'],'exact_total_original_native_candidates':counts['original']+counts['original-generated'],'generated_scope':dict(generated_scope),'modified_source_header_candidates':counts['source-header-port'],'modified_source_include_candidates':counts['source-include-port'],'modified_source_security_candidates':counts['source-security-port'],'modified_dependency_header_candidates':counts['source-dependency-port'],'previous_ledger_artifact_id':18380919658,'previous_payloads_not_rehydrated':True,'compressed_referenced_zip_bytes':zip_bytes,'compressed_zip_cap_bytes':600000000,'expanded_payload_bytes_not_zip_size':payload_total,'separate_swift_source_candidates_not_credited':[18379281297,18379815768,18381076084,18382007538],'distinct_swift_source_candidate_slots':3,'logger_actual_native_source_port_artifact_id':18382007538,'logger_provider_observation_commit':'9ee830a3a4461b66b8b413d762b6c10c3fd3507e','connection_provider_observation_commit':'ab5c2d202022759552a902c69e1c841695a04cd9','connection_candidate_latest_standard_cast':18381076084,'separate_shader_source_evidence_not_credited':18379513942,'payload_bytes':payload_total,'receipts':receipts,'all_archive_and_inner_object_sha256_checked':True,'packed_receipts':sum(bool(r.get('packed_receipt')) for r in receipts),'all_packed_members_independently_rechecked':True,'strict_linked':False,'framework_created':False,'device_runtime_verified':False}
(out/'ledger-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
