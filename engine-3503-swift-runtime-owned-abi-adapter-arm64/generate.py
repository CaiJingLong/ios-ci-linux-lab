#!/usr/bin/env python3
# Only adapt exact self-owned names. All receiver/result metadata remain actual provider/compiler values.
import pathlib,re,sys,json
w,out=map(pathlib.Path,sys.argv[1:]); old=(w/'provider.ll').read_text(); ref=(w/'reference.ll').read_text(); dyn=(w/'resilient.ll').read_text()
def shape(ir,needle,kind):
    m=re.search(r'^'+kind+r'\b[^\n]*?swiftcc\s+(.*?)\s+@"?(\$s[^"\s(]*'+needle+r'[^"\s(]*)"?\(',ir,re.M)
    assert m,(needle,kind)
    pos=m.end(); depth=1; last=pos; params=[]
    while pos<len(ir):
        c=ir[pos]
        if c in '([{<':depth+=1
        elif c in ')]}>':
            depth-=1
            if depth==0:
                if ir[last:pos].strip():params.append(ir[last:pos].strip())
                break
        elif c==',' and depth==1:params.append(ir[last:pos].strip());last=pos+1
        pos+=1
    def typ(x):
        q=re.search(r'\{[^}]*\}|\b(?:ptr|void|i64|i8|i1)\b',x).group()
        return re.findall(r'\b(?:ptr|i64|i8|i1)\b',q) if q.startswith('{') else q
    def attrs(x):
        return [a for a in ('sret','swiftself','swifterror','swiftasync','signext','zeroext','byval') if re.search(r'\b'+a+r'\b',x)]
    return {"name":m.group(2),"ret":typ(m.group(1)),"args":[typ(x) for x in params],"attrs":[attrs(x) for x in params],"line":ir[m.start():ir.index('\n',m.start())]}
apis=['makeFrozen','copyFrozen','readFrozen','evaluateOpaque']
d={a:{k:shape(ir,'evaluateB0_4bias9transform' if a=='evaluateOpaque' else a,'define' if k=='provider' else 'declare') for k,ir in [('provider',old),('reference',ref),('resilient',dyn)]} for a in apis}
(out/'abi-facts.json').write_text(json.dumps(d,indent=2))
def abi(x):return x['ret'],x['args'],x['attrs']
for v in d.values():
    assert len({x['name'] for x in v.values()})==1
    assert abi(v['provider'])==abi(v['reference'])
    assert abi(v['provider'])!=abi(v['resilient'])
m,c,r,e=(d[a] for a in apis); ts=['i64','ptr','i1']; ag='{ '+', '.join(ts)+' }'
assert m['provider']['ret']==c['provider']['ret']==ts
assert m['provider']['args']==['i64','i64','i1']
assert c['provider']['args']==r['provider']['args']==ts
assert r['provider']['ret']=='i64'
assert m['resilient']['ret']==c['resilient']['ret']=='void'
assert m['resilient']['args']==['ptr','i64','i64','i1'] and m['resilient']['attrs'][0]==['sret']
assert c['resilient']['args']==['ptr','ptr'] and c['resilient']['attrs'][0]==['sret']
assert r['resilient']['args']==['ptr'] and r['resilient']['ret']=='i64'
# Genuine generic protocol and opaque return: infer only the displaced concrete triple from exact own ABI.
p,q=e['provider'],e['resilient']
assert p['ret']==q['ret']=='void'
assert p['attrs'][0]==q['attrs'][0]==['sret']
assert any('swiftself' in x for x in p['attrs']) and any('swiftself' in x for x in q['attrs'])
positions=[i for i in range(len(q['args'])) if q['args'][i]=='ptr' and p['args'][i:i+3]==ts and p['args'][:i]==q['args'][:i] and p['args'][i+3:]==q['args'][i+1:] and p['attrs'][:i]==q['attrs'][:i] and p['attrs'][i+3:]==q['attrs'][i+1:]]
assert len(positions)==1,(p,q)
idx=positions[0]
def quote(s):return '@"'+s+'"'
def n(a):return d[a]['provider']['name']
def ret(x):return ag if x['ret']==ts else x['ret']
def argtyp(t,attrs):
    assert not any(x in attrs for x in ('swifterror','swiftasync','byval'))
    return t+(' '+ ' '.join('sret(i8)' if x=='sret' else x for x in attrs) if attrs else '')
def declaration(v,named=False):
    return ', '.join(argtyp(t,attrs)+(f' %a{i}' if named else '') for i,(t,attrs) in enumerate(zip(v['args'],v['attrs'])))
lines=['target triple = "aarch64-unknown-linux-gnu"']
for a in apis:
 v=d[a]['provider'];lines.append('declare swiftcc '+ret(v)+' '+quote('__real_'+n(a))+'('+declaration(v)+')')
for a in apis:
 p,q=(d[a][k] for k in ('provider','resilient'))
 lines.append('define swiftcc '+ret(q)+' '+quote('__wrap_'+n(a))+'('+declaration(q,True)+') {')
 source=1 if a=='copyFrozen' else 0 if a=='readFrozen' else idx if a=='evaluateOpaque' else None
 if source is not None:
  lines += [f'  %second = getelementptr i8, ptr %a{source}, i64 8',f'  %third = getelementptr i8, ptr %a{source}, i64 16',f'  %v0 = load i64, ptr %a{source}, align 8','  %v1 = load ptr, ptr %second, align 8','  %byte = load i8, ptr %third, align 1','  %v2 = trunc i8 %byte to i1']
 if a=='makeFrozen': argnames=[f'%a{x}' for x in range(1,4)]
 elif a in ('copyFrozen','readFrozen'):argnames=['%v0','%v1','%v2']
 else:argnames=[f'%a{x}' for x in range(idx)]+['%v0','%v1','%v2']+[f'%a{x}' for x in range(idx+1,len(q['args']))]
 assert len(argnames)==len(p['args'])
 args=', '.join(argtyp(t,attrs)+' '+v for t,attrs,v in zip(p['args'],p['attrs'],argnames))
 call='call swiftcc '+ret(p)+' '+quote('__real_'+n(a))+'('+args+')'
 if a=='evaluateOpaque':lines+=['  '+call,'  ret void','}']
 elif a=='readFrozen':lines+=['  %answer = '+call,'  ret i64 %answer','}']
 else:
  lines+=['  %direct = '+call,f'  %w0 = extractvalue {ag} %direct, 0',f'  %w1 = extractvalue {ag} %direct, 1',f'  %w2 = extractvalue {ag} %direct, 2','  %out1 = getelementptr i8, ptr %a0, i64 8','  %out2 = getelementptr i8, ptr %a0, i64 16','  %boolbyte = zext i1 %w2 to i8','  store i64 %w0, ptr %a0, align 8','  store ptr %w1, ptr %out1, align 8','  store i8 %boolbyte, ptr %out2, align 1','  ret void','}']
(w/'adapter.ll').write_text('\n'.join(lines)+'\n')
(w/'wraps.txt').write_text('\n'.join(n(a) for a in apis)+'\n')
(out/'adapter.ll').write_text((w/'adapter.ll').read_text())
(out/'generic-opaque-control.json').write_text(json.dumps({"displaced_triple_index":idx,"opaque_sret_preserved":True,"swiftself_preserved":True,"all_other_parameters_and_special_attributes_preserved":True},indent=2))
print('EXACT_SELF_OWNED_ARM64_DIRECT17_INDIRECT_AND_GENERIC_OPAQUE_SHAPES_VERIFIED')
