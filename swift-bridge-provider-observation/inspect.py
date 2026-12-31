#!/usr/bin/env python3
"""Read only original publisher's open-source application release import tables; no execution or system binary retrieval."""
import hashlib, io,json,os,pathlib,plistlib,struct,urllib.request,zipfile
out=pathlib.Path('lab-output/swift-bridge-provider-observation');out.mkdir(parents=True,exist_ok=True)
wanted=['_$ss38_bridgeAnythingNonVerbatimToObjectiveCyyXlxnlF','_objc_getClass','_$sSS23_bridgeToObjectiveCImplyXlyF']
def get(url,limit):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Flutter-Linux-public-ABI-observation'}),timeout=45) as r:
  b=r.read(limit+1)
  if len(b)>limit:raise ValueError('bounded download skipped')
  return b
def sha(b):return hashlib.sha256(b).hexdigest()
def version(v):return [v>>16,(v>>8)&255,v&255]
def parse(b):
 if b[:4] in (b'\xca\xfe\xba\xbe',b'\xca\xfe\xba\xbf'):
  fat64=b[3]==0xbf;n=struct.unpack_from('>I',b,4)[0];size=32 if fat64 else 20
  for i in range(n):
   q=struct.unpack_from('>IIQQII' if fat64 else '>IIIII',b,8+i*size)
   if q[0]==0x100000c:b=b[q[2]:q[2]+q[3]];break
  else:return None
 if b[:4]!=b'\xcf\xfa\xed\xfe':return None
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b)
 if cpu!=0x100000c or ft not in (2,6,8):return None
 off=32;syms=None;versions=[];libs=[];fix=None;enc=[]
 for _ in range(n):
  cmd,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
  if cmd in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
   relative=struct.unpack_from('<I',b,off+8)[0]
   libs.append({'name':b[off+relative:b.index(b'\0',off+relative,off+z)].decode(),'load_command':hex(cmd)})
  if cmd==0x32:versions.append(list(struct.unpack_from('<III',b,off+8)))
  if cmd==0x25:versions.append([2,*struct.unpack_from('<II',b,off+8)])
  if cmd==2:syms=struct.unpack_from('<IIII',b,off+8)
  if cmd==0x80000034:fix=struct.unpack_from('<II',b,off+8)
  if cmd==0x2c:enc.append(struct.unpack_from('<III',b,off+8)[2])
  off+=z
 if not any(v[0]==2 for v in versions) or any(enc):return None
 observed={}
 if syms:
  symoff,nsyms,stroff,strsize=syms
  for i in range(nsyms):
   strx,typ,sect,desc,val=struct.unpack_from('<IBBHQ',b,symoff+i*16)
   if typ&0xe0 or typ&0xe or not typ&1:continue
   name=b[stroff+strx:b.index(b'\0',stroff+strx,stroff+strsize)].decode(errors='replace')
   if name not in wanted:continue
   ord=desc>>8
   if 0<ord<=len(libs):
    observed.setdefault(name,[]).append({'source':'actual_nlist_undefined','ordinal':ord,'weak_reference':bool(desc&0x40),**libs[ord-1]})
 if fix:
  pos,size=fix;raw=b[pos:pos+size];v,starts,imports,symbols,count,fmt,symfmt=struct.unpack_from('<7I',raw)
  if symfmt==0 and fmt in (1,2,3):
   stride={1:4,2:8,3:16}[fmt]
   for i in range(count):
    data=struct.unpack_from('<Q' if fmt==3 else '<I',raw,imports+i*stride)[0]
    ordinal=data& (0xffff if fmt==3 else 0xff)
    weak=bool(data&(1<<(16 if fmt==3 else 8)))
    nameoffset=data>>(32 if fmt==3 else 9)
    st=symbols+nameoffset
    name=raw[st:raw.index(b'\0',st)].decode(errors='replace')
    if name in wanted and 0<ordinal<=len(libs):
     observed.setdefault(name,[]).append({'source':'actual_chained_fixups_import','ordinal':ordinal,'weak_reference':weak,**libs[ordinal-1]})
 return {'native_slice_sha256':sha(b),'native_slice_bytes':len(b),'platform':2,'minimum_os':[version(v[1]) for v in versions if v[0]==2],'observed':observed,'filetype':ft}
repos=['Aidoku/Aidoku','iRayanKhan/BundleReader','altstoreio/AltStore']
result=[];seen=set();errors=[];count=0
for repo in repos:
 try:
  entries=json.loads(get('https://api.github.com/repos/'+repo+'/releases?per_page=30',4_000_000))
  # Select latest small actual primary app and then earlier releases to obtain min iOS <=15 coverage.
  assets=[(rel,a) for rel in entries for a in rel.get('assets',[]) if a['name'].lower().endswith('.ipa') and 'tvos' not in a['name'].lower() and 'macos' not in a['name'].lower() and 0<a['size']<=60_000_000]
  selected=[]
  if assets:selected=[assets[0]]
  if len(assets)>1:selected.append(assets[-1])
  for rel,a in selected:
   if a['id'] in seen or count>=5:continue
   seen.add(a['id']); count+=1
   try:
    b=get(a['browser_download_url'],60_000_000)
    assert len(b)==a['size']
    if a.get('digest'): assert a['digest']=='sha256:'+sha(b)
    z=zipfile.ZipFile(io.BytesIO(b))
    plists=[m for m in z.namelist() if m.startswith('Payload/') and m.endswith('.app/Info.plist') and m.count('/')==2]
    assert plists, 'no top-level app plist'
    for member in plists:
     info=plistlib.loads(z.read(member));native=member.rsplit('/',1)[0]+'/'+info['CFBundleExecutable']
     row=parse(z.read(native))
     if row is not None:
      row.update(repository=repo,release_tag=rel['tag_name'],published_at=rel['published_at'],release_url=rel['html_url'],asset_id=a['id'],asset_name=a['name'],asset_sha256=sha(b),asset_declared_digest=a.get('digest'),asset_bytes=len(b),asset_url=a['browser_download_url'],member=native,app_minimum=info.get('MinimumOSVersion'),app_bundle_id=info.get('CFBundleIdentifier'))
      result.append(row);print('PUBLIC_NATIVE_IMPORT_OBSERVATION',json.dumps(row),flush=True)
   except Exception as e:errors.append({'repo':repo,'asset':a['name'],'error':repr(e)})
 except Exception as e:errors.append({'repo':repo,'error':repr(e)})
summary={'source':'publisher GitHub open-source application release archives; no proprietary SDK, Apple OS files, or execution','requested_symbols':wanted,'observations':result,'errors':errors,'attempted_assets':count,'verified_provider_observations':sum(len(o['observed']) for o in result)}
(out/'provider-observation.json').write_text(json.dumps(summary,indent=2)+'\n')
print('PUBLIC_NATIVE_PROVIDER_SUMMARY',json.dumps(summary),flush=True)
