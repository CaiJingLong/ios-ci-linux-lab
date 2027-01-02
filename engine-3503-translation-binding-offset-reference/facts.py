#!/usr/bin/env python3
# Numeric offsets and ABI return mapping only from self-authored public client.
# Never output raw compiler IR, private type declarations, Apple SDK or objects.
import pathlib,re,sys,json
mode,w,out,extra=sys.argv[1:];w=pathlib.Path(w);out=pathlib.Path(out)
def write(n,x):(out/n).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
if mode=='failure':
    errors={f.name:[re.sub(r'/(?:Applications|Users)/[^ ]+','<runner-path>',l)[:240] for l in f.read_text(errors='replace').splitlines() if 'error:' in l][:6] for f in w.glob('*.log')}
    write('failure.json',{'exit':int(extra),'errors':errors,'numeric_facts_only':True});sys.exit(0)
def split_top(s):
    d=0;last=0;parts=[]
    for i,c in enumerate(s):
        if c in '([{<':d+=1
        elif c in ')]}>':d-=1
        elif c==',' and d==0:parts.append(s[last:i].strip());last=i+1
    parts.append(s[last:].strip());return parts
def round_up(n,a):return (n+a-1)//a*a
def extract(ir):
    defs={}
    for line in ir.splitlines():
        m=re.match(r'^(%[^ ]+) = type (.*)$',line)
        if m:defs[m[1]]=m[2]
    def resolve(t):
        if t.startswith('%'):return defs[t]
        return t
    def layout(t):
        t=resolve(t)
        if t=='ptr' or t.startswith('ptr '):return 8,8
        if t in ('double','i64'):return 8,8
        if t in ('i32','float'):return 4,4
        if t in ('i16','half'):return 2,2
        if t in ('i1','i8'):return 1,1
        if t=='i128':return 16,16
        if t.startswith('['):
            m=re.fullmatch(r'\[(\d+) x (.*)\]',t);assert m,t
            size,align=layout(m[2]);return int(m[1])*round_up(size,align),align
        if t.startswith('{') or t.startswith('<{'):
            sz,al,_=structlayout(t);return sz,al
        raise ValueError('unrecognized type class')
    def structlayout(t):
        t=resolve(t);packed=t.startswith('<{')
        xs=split_top(t[2:-2] if packed else t[1:-1]);pos=0;maxalign=1;offsets=[]
        for x in xs:
            sz,al=layout(x);al=1 if packed else al
            pos=round_up(pos,al);offsets.append(pos);pos+=sz;maxalign=max(maxalign,al)
        return round_up(pos,maxalign),maxalign,offsets
    def gep_offset(t,indices):
        sz,al=layout(t);off=indices[0]*round_up(sz,al)
        for i in indices[1:]:
            t=resolve(t)
            if t.startswith('{') or t.startswith('<{'):
                _,_,offsets=structlayout(t);off+=offsets[i]
                t=split_top(t[2:-2] if t.startswith('<{') else t[1:-1])[i]
            elif t.startswith('['):
                m=re.fullmatch(r'\[(\d+) x (.*)\]',t);t=m[2];sz,al=layout(t);off+=i*round_up(sz,al)
            else:raise ValueError('unexpected aggregate path')
        return off
    m=next((m for m in re.finditer(r'(?m)^define [^\n]*bindingLoadReference[^\n]*\{\n(.*?)^\}',ir,re.S|re.M) if 'bindingLoadReference' in m.group().splitlines()[0]),None)
    assert m
    head=m.group().splitlines()[0];body=m.group(1)
    # Exact public signature expects one pointer input; source address identity.
    p=re.search(r'@(?:"[^"]+"|[^ (]+)\(ptr[^,)]* (%[\w.]+)\)',head);assert p,head[:60]
    base=p[1];ptrs={base:0};loads={};aliases={};inserts={}
    for l in body.splitlines():
        l=l.strip()
        g=re.match(r'(%[\w.]+) = getelementptr(?: inbounds)?(?: nuw| nusw)* (.*)',l)
        if g:
            parts=split_top(g[2].split(', !')[0]);mt=re.search(r'(%[\w.]+)$',parts[1])
            if mt and mt[1] in ptrs:
                inds=[int(re.search(r'(-?\d+)$',x)[1]) for x in parts[2:]]
                ptrs[g[1]]=ptrs[mt[1]]+gep_offset(parts[0],inds)
        load=re.match(r'(%[\w.]+) = load (ptr|i\d+), ptr(?: [^, ]+)* (%[\w.]+),',l)
        if load and load[3] in ptrs:
            loads[load[1]]={'type':load[2],'byte_offset':ptrs[load[3]]}
        else:
            # normal LLVM spelling has no attribute between ptr and source
            load=re.match(r'(%[\w.]+) = load (ptr|i\d+), ptr (%[\w.]+),',l)
            if load and load[3] in ptrs:loads[load[1]]={'type':load[2],'byte_offset':ptrs[load[3]]}
        trunc=re.match(r'(%[\w.]+) = trunc(?: nuw| nsw)* i\d+ (%[\w.]+) to i\d+',l)
        if trunc:aliases[trunc[1]]=trunc[2]
        retain=re.match(r'(%[\w.]+) = .*call ptr @swift_retain\(ptr (%[\w.]+)',l)
        if retain:aliases[retain[1]]=retain[2]
        ins=re.match(r'(%[\w.]+) = insertvalue \{\s*i64,\s*ptr,\s*i1\s*\} (?:%[\w.]+|poison|undef), (i64|ptr|i1) (%[\w.]+), (\d+)',l)
        if ins:inserts[int(ins[4])]=(ins[2],ins[3])
    def load_for(v):
        seen=set()
        while v in aliases and v not in seen:seen.add(v);v=aliases[v]
        return loads.get(v)
    mapping=[{'return_index':i,'return_type':t,'load':load_for(v)} for i,(t,v) in sorted(inserts.items())]
    return {'direct_aggregate_shape_in_signature':bool(re.search(r'swiftcc\s+\{\s*i64,\s*ptr,\s*i1\s*\}',head)),'public_buffer_numeric_loads':sorted(loads.values(),key=lambda x:(x['byte_offset'],x['type'])),'return_operand_mapping':mapping}
res={'scope':'Public Apple-local own Binding pointer consumer; numeric load offsets only, no raw Apple SDK/module/type declarations/IR/object output','toolchain':(w/'toolchain.txt').read_text().splitlines(),'profiles':{}}
for p in ('Osize','Onone'):
    ir=(w/(p+'.ll')).read_text()
    try:res['profiles'][p]=extract(ir)
    except Exception as e:res['profiles'][p]={'numeric_mapping_unresolved':type(e).__name__}
write('binding-offset-facts.json',res)
assert any(x.get('return_operand_mapping') and len(x['return_operand_mapping'])==3 and all(y['load'] for y in x['return_operand_mapping']) for x in res['profiles'].values()),'No direct mapping proven; no guess'
