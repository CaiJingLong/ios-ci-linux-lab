import struct,io,pathlib,json,collections,re,argparse,hashlib,uuid
from elftools.dwarf.dwarfinfo import DWARFInfo, DebugSectionDescriptor, DwarfConfig
p=argparse.ArgumentParser();p.add_argument('dsym',type=pathlib.Path);p.add_argument('internal_symbols',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--component-dir',type=pathlib.Path);args=p.parse_args()
receipt=json.loads(args.internal_symbols.read_text());b=args.dsym.read_bytes();assert hashlib.sha256(b).hexdigest()==receipt['official_dsym_sha256'];h=struct.unpack_from('<IiiIIIII',b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==10;off=32;sections={};sect=[];uid=None
for i in range(h[4]):
 cmd,size=struct.unpack_from('<II',b,off)
 if cmd==2:so,ns,st,ss=struct.unpack_from('<IIII',b,off+8)
 if cmd==0x1b:uid=str(uuid.UUID(bytes=b[off+8:off+24])).upper()
 if cmd==0x19:
  for j in range(struct.unpack_from('<I',b,off+64)[0]):
   p=off+72+80*j;n=b[p:p+16].rstrip(b'\0').decode();seg=b[p+16:p+32].rstrip(b'\0').decode();sect.append(seg+','+n)
   a,z,f=struct.unpack_from('<QQI',b,p+32)
   if seg=='__DWARF':sections[n[2:]]=DebugSectionDescriptor(io.BytesIO(b[f:f+z]),n,f,z,a)
 off+=size
assert uid==receipt['official_dsym_uuid']==receipt['official_runtime_uuid']
kwargs={}
import inspect
for k in inspect.signature(DWARFInfo).parameters:
 if k!='config':kwargs[k]=sections.get(k.removesuffix('_sec'))
d=DWARFInfo(DwarfConfig(True,'AArch64',8),**kwargs)
ar=d.get_aranges()
print('ARanges',len(ar.entries), 'CU offsets',len(set(x.info_offset for x in ar.entries)))
ss=b[st:st+ss]; sy=[]
for i in range(ns):
 ni,t,s,de,v=struct.unpack_from('<IBBHQ',b,so+i*16)
 if not ni or t&0xe0 or t&0xe!=0xe or not s or sect[s-1]!='__TEXT,__text':continue
 name=ss[ni:ss.find(b'\0',ni)].decode('utf8','replace');sy.append((name,v))
miss=set(receipt['text']['official_only'])
paths={}
def dirname(cu):
 top=d.get_CU_at(cu).get_top_DIE()
 q=top.attributes.get('DW_AT_name')
 return q.value.decode('utf8','replace') if q and isinstance(q.value,bytes) else str(q.value) if q else None
# Actual address mapping (not name heuristic); fallback no attribution.
for name,v in sy:
 cu=ar.cu_offset_at_addr(v)
 if cu is not None and cu not in paths:
  try:paths[cu]=dirname(cu)
  except Exception as e:paths[cu]=None
print('CU name paths',len(paths),sum(v is not None for v in paths.values()))
def cat(s):
 if s is None:return 'unclassified/no arange'
 x=s.lower()
 if 'third_party/dart' in x or 'dart/runtime' in x:return 'Dart VM'
 if 'impeller/' in x:return 'Impeller'
 if 'skia/' in x:return 'Skia'
 if 'fml/' in x:return 'FML'
 if 'display_list/' in x:return 'DisplayList'
 if 'swift' in x:return 'Swift'
 if 'shell/' in x or 'lib/ui/' in x or 'runtime/' in x or 'flutter/' in x and '/third_party/' not in x:return 'Flutter engine/embedder'
 if 'third_party/' in x:return 'Third-party'
 if 'libcxx' in x or 'libc++' in x:return 'C++ runtime'
 return 'Other'
rows={}
for name,v in sy:
 cu=ar.cu_offset_at_addr(v)
 n=paths.get(cu)
 rows.setdefault(name,[]).append({'address':hex(v),'cu_path':n,'category':cat(n)})
print('actual address rows', len(rows))
for name,vals in [('all',rows),('missing',{k:v for k,v in rows.items() if k in miss})]:
 c=collections.Counter(y['category'] for v in vals.values() for y in v)
 print(name,len(vals),c)
print('missing source candidates grouped')
q=collections.Counter(y['cu_path'] for k in miss for y in rows[k]); print(q.most_common(35))
assert miss<=set(rows)
selected={k:v for k,v in sorted(rows.items()) if k in miss}
args.output.write_text(json.dumps(selected,indent=2)+'\n')
if args.component_dir:
    groups={}
    for name,records in selected.items():
        for record in records:
            groups.setdefault(record['category'],{}).setdefault(name,[]).append(record)
    index={}
    for category,group in sorted(groups.items()):
        slug=re.sub(r'[^a-z0-9]+','-',category.lower()).strip('-')
        folder=args.component_dir/slug;folder.mkdir(parents=True,exist_ok=True)
        rel=f'{slug}/official-only-code.json'
        (folder/'official-only-code.json').write_text(json.dumps(group,indent=2)+'\n')
        index[category]={'distinct_names':len(group),'address_records':sum(map(len,group.values())),'path':rel}
    (args.component_dir/'index.json').write_text(json.dumps(index,indent=2,sort_keys=True)+'\n')

