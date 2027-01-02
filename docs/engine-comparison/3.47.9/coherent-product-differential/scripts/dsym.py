import pathlib,struct,collections,json,re
def parse(n):
 b=pathlib.Path(n).read_bytes();h=struct.unpack_from('<IiiIIIII',b);assert h[0]==0xfeedfacf
 off=32; sy=None; sect=[]
 for i in range(h[4]):
  cmd,size=struct.unpack_from('<II',b,off)
  if cmd==0x1b:uuid=b[off+8:off+24].hex()
  if cmd==2:sy=struct.unpack_from('<IIII',b,off+8)
  if cmd==0x19:
   cnt=struct.unpack_from('<I',b,off+64)[0]
   for j in range(cnt):
    p=off+72+j*80
    sect.append(b[p+16:p+32].rstrip(b'\0').decode()+','+b[p:p+16].rstrip(b'\0').decode())
  off+=size
 so,ns,st,ss=sy
 print(n,h,'uuid',uuid,'nlist',ns,'sections',sect)
 ss=b[st:st+ss]; rows=[];oso='';paths={}
 for i in range(ns):
  ni,t,s,d,v=struct.unpack_from('<IBBHQ',b,so+16*i)
  if not ni:continue
  name=ss[ni:ss.find(b'\0',ni)].decode('utf8','replace')
  if t==0x66:oso=name
  if t==0x64 and not name:oso=''
  if t in (0x24,0x26,0x20) and oso and name:paths.setdefault(name,set()).add(oso)
  rows.append((name,t,s,d,v))
 # defined section symbol only; remove stabs and external U
 defs={name for name,t,s,d,v in rows if (t&0xe0)==0 and (t&0xe)==0xe and s}
 txt={name for name,t,s,d,v in rows if (t&0xe0)==0 and (t&0xe)==0xe and s and sect[s-1]=='__TEXT,__text'}
 print('defined',len(defs),'text',len(txt),'stabs',sum(bool(x[1]&0xe0) for x in rows),'symbol counts',collections.Counter(hex(x[1]) for x in rows))
 return uuid,defs,txt,rows,paths
a,A,At,ar,ap=parse('official'); d,D,Dt,dr,dp=parse('official.dwarf'); c,C,Ct,cr,cp=parse('candidate')
assert a==d
for label,a,c in [('defined',D,C),('code',Dt,Ct)]:
 print(label,'common',len(a&c),'official_only',len(a-c),'candidate_only',len(c-a))
 for k,vec in [('official_only',a-c),('candidate_only',c-a),('common',a&c)]:pathlib.Path('dsym-'+label+'-'+k+'.txt').write_text('\n'.join(sorted(vec)))
# classify names from actual comparison (not source CU). conservative first match.
def cat(s):
 if s.startswith('_$s') or 'InternalFlutterSwift' in s or s.startswith(('_swift','__swift','_Tt')):return 'Swift'
 if s.startswith(('_Dart','_Dart_', '__ZN4dart','__ZNK4dart','__ZTVN4dart','__ZTIN4dart','__ZTSN4dart')) or 'N4dart' in s:return 'Dart VM'
 if 'impeller' in s.lower():return 'Impeller'
 if 'display_list' in s.lower() or 'DisplayList' in s:return 'DisplayList'
 if s.startswith(('+[','-[','_OBJC_')) or 'N7flutter' in s or 'Flutter' in s:return 'Flutter embedder/engine'
 if 'N3fml' in s or 'NKS_3fml' in s:return 'FML'
 if re.match(r'_(?:hb_|FT_|tt_|cff_|png_|jpeg_|WebP|ZSTD_|BZ2_|deflate|inflate|CRC|crc32|u_|ucnv_|ubidi_|uloc_|ucol_|utext_|uregex_|uprop_|utf8_|icu_|XML_|EVP_|SSL_|BN_)',s) or 'N6icu_' in s:return 'third-party (prefix heuristic)'
 if 'Skia' in s or re.match(r'__(?:Z[NKTVIS]+)?[0-9]+(?:Sk|sk)[A-Z_a-z]',s) or re.search(r'N[0-9]+(?:Sk|sk)[A-Z_a-z]',s) or 'skgpu' in s:return 'Skia (name heuristic)'
 if s.startswith(('__ZNSt','__ZNKSt','__ZTVNSt','__ZTSNSt','__ZTINSt','__ZGVNSt')):return 'C++ stdlib'
 return 'unclassified'
o={}
for grp,x,y in [('defined',D,C),('code',Dt,Ct)]:
 groups={}
 for typ,rows in [('official_only',x-y),('candidate_only',y-x),('common',x&y)]:
  q=collections.defaultdict(list)
  for s in sorted(rows):q[cat(s)].append(s)
  print(grp,typ,{k:len(v) for k,v in q.items()});groups[typ]=q
 o[grp]=groups
pathlib.Path('dsym-components.json').write_text(json.dumps(o,indent=2))
# actual no-strip local names in official reloc metadata as distinct evidence
pat=re.compile(r"symName: (.*?), symObjAddr: ")
rn={m.group(1).strip("'") for m in pat.finditer(pathlib.Path('official-reloc.yml').read_text())}
print('relocation distinct names',len(rn),'common candidate symbols',len(rn&C),'not candidate',len(rn-C),'in dsym',len(rn&D))
