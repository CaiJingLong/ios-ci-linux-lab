#!/usr/bin/env python3
"""Repackage *immutable* previous app shader assets and new legacy MTLB bytes.
No compilation of shaders or Apple SDK, no physical runtime claim."""
import pathlib,sys,json,hashlib,struct,plistlib,shutil
old,legacy,app,out=map(pathlib.Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
old_six={
 'threadgroup_sizing_test.comp':('811fb1ecdd759d1cd7ef091252109b04ffa0ba3d7be38f181bf5ba3aa4841c2d',3),
 'compute_3d_test.comp':('ed904c4adf44a54539d5a60ec2a1bf6c1c3fc0e0e97f01b9d919d4874e5cfe1f',3),
 'clip.vert':('0b9a2c8c8928557d26507b358eadc65815076b82d12e33934662d31d7ece02d0',1),
 'clip.frag':('a58d43e5b3f2c50fba694e0db5483abd897a94bc13612d60b3ccc9445de7b12c',2),
 'solid_fill.vert':('da42153f62d1fa407ee06423d253892a8c216481f8bf44c5d89906cb87adb895',1),
 'solid_fill.frag':('d6acf16a47f27c69f17d7d5447ae48bb473856f2b904b85921af7b0441fd0331',2)}
rows=plistlib.loads((app/'AIRManifest.plist').read_bytes())
assert len(rows)==6 and set(r['shader'] for r in rows)==set(old_six)
assert not list(app.rglob('embedded.mobileprovision')) and not list(app.rglob('Flutter.framework'))
for r in rows:
 d,stage=old_six[r['shader']]
 assert r['stage']==stage and r['metallib_sha256']==d
 for key in ('metallib','msl','reflection'):
  p=app/r[key]
  assert p.resolve().is_relative_to(app.resolve()) and sha(p)==r[key+'_sha256']
 b=(app/r['metallib']).read_bytes()
 assert b[:4]==b'MTLB' and b[11]==0x82 and struct.unpack_from('<H',b,12)[0]==18
(out/'modern-manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
print('REUSED_EXACT_6_MODERN_LIBRARIES_6_ORIGINAL_MSL_6_REFLECTIONS')
expected={
 'clip.vert':'2b5c1b4741fce9cc8615fc5b61f4c5a14cd928fab402272cca4abbf8a64c3f39',
 'clip.frag':'09ee81ae132ad304e72aa1e017127d835280a183861205995c52692864aa7e0e',
 'solid_fill.vert':'fef251adf3315d2d24d702e94af9e377ddd7b9f3535fe41f435cef9af5ce780d',
 'solid_fill.frag':'6ee64ed550418765a5dfaddc1700b1235100ed64cbd3ccc55d4ec26d1402ed4e',
 'rrect_like_blur.vert':'536f05dfa0a05adecdbd60d6df880dbb3fd1a9728406f8e94fa875fb97036bf0',
 'circle.vert':'ec394c710520f4a0969546e8eb186dab8f57be30f17db67829030c9250b8ab59',
 'filter_position.vert':'9c6836c9b5649363bab52f20812880329bd85d24e60fc8aa4765a66feed39c83',
 'runtime_effect.vert':'8faa169b21804c7db407acccb99a61dcf19e0419b43f777dff66bffd8b02c518',
 'rrect_blur.frag':'757feae1a5b4f880cbf482f56dd747f8942f6c9718cdc5a174f9c137fc28f064',
 'rsuperellipse_blur.frag':'28a1e21fada1240dd5a8a840db08e3a45e18e05943d5bf6b1e8f335dfda2d3ab'}
summary=json.loads((legacy/'summary.json').read_text())
assert summary['legacy_individual_structural_candidates']==10 and not summary['device_runtime_verified'] and not summary['whole_original_entity_library_replacement']
byname={r['entry']:r for r in summary['results']}
assert len(byname)==10 and {r['shader'] for r in byname.values()}==set(expected)
partial=json.loads((legacy/'partial-library-validation.json').read_text())
assert partial['partial_library_entries']==10 and partial['required_entity_entries']==57 and partial['remaining']==47 and not partial['physical_gpu_verified'] and not partial['whole_entity_replacement']
combined=legacy/'partial-entity-10-of-57.metallib'
assert sha(combined)==partial['sha256']=='f89646e86c37c37f4c84353a0fe2cd5bad77a1fc31b411f059f1620ed2a7d84e'
order=partial['entries_in_original_relative_order']
assert len(order)==10 and set(order)==set(byname)
def tags(s):
 i=0;r={}
 while i<len(s):
  k=s[i:i+4].decode();i+=4
  if k=='ENDT':
   assert i==len(s);return r
  n=struct.unpack_from('<H',s,i)[0];i+=2
  assert k not in r;r[k]=s[i:i+n];i+=n
 raise AssertionError('missing ENDT')
def library(p):
 b=p.read_bytes()
 assert b[:4]==b'MTLB' and struct.unpack_from('<3H',b,4)==(1,2,2) and b[10:16]==bytes(6)
 total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from('<9Q',b,16)
 assert total==len(b)==bo+bs and fo+4+fs+4==po and po+ps==qo and qo+qs==bo
 count=struct.unpack_from('<I',b,fo)[0];result=[];prev=(0,0,0);cursor=fo+4
 for _ in range(count):
  n=struct.unpack_from('<I',b,cursor)[0];t=tags(b[cursor+4:cursor+n]);cursor+=n
  entry=t['NAME'].rstrip(b'\0').decode();stage=t['TYPE'][0]
  assert struct.unpack('<4H',t['VERS'])==(2,0,1,2)
  off=struct.unpack('<3Q',t['OFFT']);assert off==prev
  size=struct.unpack('<Q',t['MDSZ'])[0];air=b[bo+off[2]:bo+off[2]+size]
  assert len(air)==size and t['HASH']==hashlib.sha256(air).digest()
  pn=struct.unpack_from('<I',b,po+off[0])[0];pt=tags(b[po+off[0]+4:po+off[0]+4+pn])
  qn=struct.unpack_from('<I',b,qo+off[1])[0];qt=tags(b[qo+off[1]+4:qo+off[1]+4+qn]);assert not qt
  assert pt==({'VATT':b'\x01\x00position\x00\x00\x80','VATY':b'\x01\x00\x04'} if stage==0 else {})
  prev=(off[0]+4+pn,off[1]+4+qn,off[2]+size);result.append((entry,stage,air))
 assert prev==(ps,qs,bs) and cursor+4==po and b[cursor:po]==b'ENDT'
 return result
combined_rows=library(combined)
assert [x[0] for x in combined_rows]==order
destination=app/'Shaders'/'Legacy';destination.mkdir()
combined_rel='Shaders/Legacy/'+combined.name
shutil.copyfile(combined,app/combined_rel)
assert sha(app/combined_rel)==sha(combined)
new=[]
for entry,stage,air in combined_rows:
 r=byname[entry];name=r['shader'];individual=legacy/(name+'.legacy.metallib')
 assert stage==r['stage'] and r['metallib_sha256']==sha(individual)==expected[name]
 assert r['deterministic'] and r['exact_original_legacy_stage_and_profile_metadata'] and not r['physical_gpu_verified']
 assert library(individual)==[(entry,stage,air)]
 assert air==(legacy/(name+'.legacy.air')).read_bytes() and hashlib.sha256(air).hexdigest()==r['air_sha256']
 rel='Shaders/Legacy/'+individual.name;shutil.copyfile(individual,app/rel);assert sha(app/rel)==sha(individual)
 new.append(dict(shader=name,entrypoint=entry,stage=stage+1,metallib=rel,combined=combined_rel,metallib_sha256=sha(individual),combined_sha256=sha(combined),air_sha256=r['air_sha256'],original_spirv_sha256=r['original_spirv_sha256'],used_spirv_sha256=r['used_spirv_sha256']))
(app/'LegacyManifest.plist').write_bytes(plistlib.dumps(new))
(out/'legacy-manifest.json').write_text(json.dumps(new,indent=2)+'\n')
shutil.copyfile(legacy/'partial-library-validation.json',out/'legacy-producer-validation.json')
shutil.copyfile(legacy/'summary.json',out/'legacy-producer-summary.json')
assert len(list(app.rglob('*.metallib')))==17
print('VERIFIED_10_LEGACY_INDIVIDUALS_SAME_AIR_AS_COMBINED',sha(combined), '17_TOTAL_LIBRARIES')
