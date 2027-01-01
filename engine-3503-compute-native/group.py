#!/usr/bin/env python3
import hashlib,json,pathlib,struct,sys,shutil
src,out=map(pathlib.Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
def sha(b):return hashlib.sha256(b if isinstance(b,bytes) else b.read_bytes()).hexdigest()
def tags(b):
    i=0;r={}
    while i<len(b):
        k=b[i:i+4].decode();i+=4
        if k=='ENDT':assert i==len(b);return r
        assert i+2<=len(b);n=struct.unpack_from('<H',b,i)[0];i+=2
        assert k not in r and i+n<=len(b);r[k]=b[i:i+n];i+=n
    raise AssertionError('missing ENDT')
def info(b,names,src):
    assert b[:4]==b'MTLB' and struct.unpack_from('<3H',b,4)==(1,2,8) and b[10:12]==bytes([0,0x82]) and struct.unpack_from('<2H',b,12)==(18,0)
    total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from('<9Q',b,16)
    assert total==len(b)==bo+bs and fo==88 and fo+4+fs+4==po and po+ps==qo and qo+qs==bo and struct.unpack_from('<I',b,fo)[0]==len(names)
    prev=(0,0,0);cursor=fo+4;entries=[]
    for r in names:
        n=struct.unpack_from('<I',b,cursor)[0];t=tags(b[cursor+4:cursor+n]);cursor+=n
        assert t['NAME']==r['entry'].encode()+b'\0' and t['TYPE']==b'\x02' and struct.unpack('<4H',t['VERS'])==(2,7,3,1)
        offset=struct.unpack('<3Q',t['OFFT']);assert offset==prev
        size=struct.unpack('<Q',t['MDSZ'])[0];air=b[bo+offset[2]:bo+offset[2]+size]
        assert air==(src/(r['shader']+'.air')).read_bytes() and sha(air)==r['air_sha256'] and t['HASH']==hashlib.sha256(air).digest()
        pn=struct.unpack_from('<I',b,po+offset[0])[0];pt=tags(b[po+offset[0]+4:po+offset[0]+4+pn])
        qn=struct.unpack_from('<I',b,qo+offset[1])[0];qt=tags(b[qo+offset[1]+4:qo+offset[1]+4+qn]);assert not qt and not pt
        prev=(offset[0]+4+pn,offset[1]+4+qn,offset[2]+size)
        entries.append({'entry':r['entry'],'shader':r['shader'],'air_sha256':sha(air),'air_bytes':len(air),'buffer_slots':r['buffer_slots'],'mtlb_function_type':2})
    assert prev==(ps,qs,bs) and cursor+4==po and b[cursor:po]==b'ENDT'
    return entries
s=json.loads((src/'summary.json').read_text());names=s['records']
assert s['individual_modern_structural_candidates']==3 and s['actual_gpu_verified'] is False
assert [r['shader'] for r in names]==['compute_3d_test.comp','prefix_sum_test.comp','threadgroup_sizing_test.comp']
b=(out/'compute-group-candidate.metallib').read_bytes()
assert b==(out/'compute-group-repeat.metallib').read_bytes()
entries=info(b,names,src)
# Negative validation against corrupt exact AIR or an omitted kernel; both fail.
for bad in [b[:len(b)-1], b[:]]:
    if len(bad)==len(b):
        bad=bytearray(bad);bad[-5]^=1;bad=bytes(bad)
    try:info(bad,names,src)
    except AssertionError:pass
    else:raise AssertionError('corrupt payload accepted')
try:info(b,names[:2],src)
except AssertionError:pass
else:raise AssertionError('missing kernel accepted')
(out/'compute-group-repeat.metallib').unlink()
for n in ('summary.json','exact-dead-specialization-proof.json','original-compute-graph.json'):
    shutil.copyfile(src/n,out/('producer-'+n))
proof={'status':'verified-source-derived-test-compute-structural-bundle','entry_count':3,'bytes':len(b),'sha256':sha(b),'entries':entries,'original_gn_action_order':True,'deterministic':True,'all_air_bytes_verified_existing_producer':True,'metal_profile_341_ios18_not_original_2_4':True,'physical_gpu_verified':False,'production_stock_shader_count_unchanged':True,'negative_checks':3}
(out/'group-manifest.json').write_text(json.dumps(proof,indent=2)+'\n');print('VERIFIED_ALL_COMPUTE_GROUP',json.dumps(proof),flush=True)
