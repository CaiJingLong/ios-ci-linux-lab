#!/usr/bin/env python3
# Only adapt the exact self-owned synthetic provider symbols and measured shapes.
import pathlib,re,sys,json,hashlib
w,out=map(pathlib.Path,sys.argv[1:]); old=(w/'provider.ll').read_text(); ref=(w/'reference.ll').read_text(); dyn=(w/'resilient.ll').read_text()
def shape(ir, needle, kind):
    m=re.search(r'^'+kind+r'\b[^\n]*?swiftcc\s+(.*?)\s+@"?(\$s[^"\s(]*'+needle+r'[^"\s(]*)"?\(',ir,re.M)
    assert m,(needle,kind)
    pos=m.end(); depth=1; last=pos; params=[]
    while pos<len(ir):
        c=ir[pos]
        if c in '([{<': depth+=1
        elif c in ')]}>':
            depth-=1
            if depth==0:
                if ir[last:pos].strip():params.append(ir[last:pos].strip())
                break
        elif c==',' and depth==1:params.append(ir[last:pos].strip());last=pos+1
        pos+=1
    def typ(x):
        q=re.search(r'\{[^}]*\}|\b(?:ptr|void|i64)\b',x).group()
        if q.startswith('{'):return re.findall(r'\b(?:ptr|i64)\b',q)
        return q
    return {"name":m.group(2),"ret":typ(m.group(1)),"args":[typ(x) for x in params],"sret":[i for i,x in enumerate(params) if "sret" in x],"line":ir[m.start():ir.index('\n',m.start())]}
apis=["makeFrozen","copyFrozen","readFrozen"]
d={a:{k:shape(ir,a,"define" if k=="provider" else "declare") for k,ir in [("provider",old),("reference",ref),("resilient",dyn)]} for a in apis}
(out/'abi-facts.json').write_text(json.dumps(d,indent=2))
def abi(x):return x['ret'],x['args'],x['sret']
for v in d.values():
    assert len({x['name'] for x in v.values()})==1
    assert abi(v['provider'])==abi(v['reference'])
    assert abi(v['provider'])!=abi(v['resilient'])
m,c,r=(d[a] for a in apis)
ts=m['provider']['ret']; assert ts in [['ptr','i64'],['i64','ptr'],['i64','i64']],ts
assert abi(m['provider'])==(ts,['i64','i64'],[])
assert abi(c['provider'])==(ts,ts,[])
assert abi(r['provider'])==('i64',ts,[])
assert abi(m['resilient'])==('void',['ptr','i64','i64'],[0])
assert abi(c['resilient'])==('void',['ptr','ptr'],[0])
assert abi(r['resilient'])==('i64',['ptr'],[])
# Compiler owns nominal type metadata and value witnesses. Adapter only passes two ABI words without retaining,
# releasing, interpreting them as fields, or creating metadata. Provider's actual calls own their conventions.
t0,t1=ts; ag='{ '+', '.join(ts)+' }'
def n(a):return d[a]['provider']['name']
def quote(s):return '@"'+s+'"'
lines=['target triple = "x86_64-unknown-linux-gnu"']
for a in apis:
 q=d[a]['provider']; ret=ag if isinstance(q['ret'],list) else q['ret']
 lines.append('declare swiftcc '+ret+' '+quote('__real_'+n(a))+'('+', '.join(q['args'])+')')
# Use the exact indirect result attribute (opaque pointee type does not affect the register convention).
for a in apis:
 args='ptr sret(i8) %result, i64 %s, i64 %t' if a=='makeFrozen' else 'ptr sret(i8) %result, ptr %value' if a=='copyFrozen' else 'ptr %value'
 lines.append('define swiftcc '+('void' if a!='readFrozen' else 'i64')+' '+quote('__wrap_'+n(a))+'('+args+') {')
 if a!='makeFrozen':
  lines += ['  %second = getelementptr i8, ptr %value, i64 8',f'  %v0 = load {t0}, ptr %value, align 8',f'  %v1 = load {t1}, ptr %second, align 8']
 arg='i64 %s, i64 %t' if a=='makeFrozen' else f'{t0} %v0, {t1} %v1'
 if a=='readFrozen':
  lines += ['  %answer = call swiftcc i64 '+quote('__real_'+n(a))+'('+arg+')','  ret i64 %answer','}']
 else:
  lines += ['  %direct = call swiftcc '+ag+' '+quote('__real_'+n(a))+'('+arg+')',f'  %a = extractvalue {ag} %direct, 0',f'  %b = extractvalue {ag} %direct, 1','  %next = getelementptr i8, ptr %result, i64 8',f'  store {t0} %a, ptr %result, align 8',f'  store {t1} %b, ptr %next, align 8','  ret void','}']
(w/'adapter.ll').write_text('\n'.join(lines)+'\n')
(w/'wraps.txt').write_text('\n'.join(n(a) for a in apis)+'\n')
(out/'adapter.ll').write_text((w/'adapter.ll').read_text())
print('EXACT_SELF_OWNED_DIRECT_AND_INDIRECT_SHAPES_VERIFIED')
