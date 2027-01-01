"""Exact prior validated Position-only transform; original raw-ID proof, applied to old Line vertex."""
import struct,re
def decode(data):
    assert len(data)%4==0
    ws=list(struct.unpack('<'+'I'*(len(data)//4),data));assert ws[0]==0x07230203
    h=ws[:5];ops=[];i=5
    while i<len(ws):
        n=ws[i]>>16;op=ws[i]&65535;assert n>0 and i+n<=len(ws)
        ops.append((op,ws[i+1:i+n]));i+=n
    assert i==len(ws);return h,ops
def encode(h,ops):
    ws=list(h)
    for op,a in ops:ws.extend([((len(a)+1)<<16)|op]+a)
    return struct.pack('<'+'I'*len(ws),*ws)
def string_words(s):
    b=s.encode()+b'\0';b+=b'\0'*((-len(b))%4)
    return list(struct.unpack('<'+'I'*(len(b)//4),b))
def string_end(words,start):
    for i in range(start,len(words)):
        if 0 in struct.pack('<I',words[i]):return i+1
    raise AssertionError("unterminated entry point string")
def original_text_ids(asm,which):
    pattern=re.compile(r'(?<![A-Za-z0-9_])%'+str(which)+r'(?![0-9])')
    return [line.strip() for line in asm.splitlines() if re.match(r'^\s*(?:%\d+\s*=\s*)?Op\w+\b',line) and pattern.search(line)]
def adapt(data,asm,entry):
    h,ops=decode(data)
    structs={a[0]:a[1:] for op,a in ops if op==30}
    ptrs={a[0]:(a[1],a[2]) for op,a in ops if op==32}
    floats={a[0]:a[1] for op,a in ops if op==22}
    vecs={a[0]:(a[1],a[2]) for op,a in ops if op==23}
    ints={a[0]:a[1] for op,a in ops if op==21}
    constants={a[1]:a[2] for op,a in ops if op==43 and len(a)==3 and ints.get(a[0])==32}
    decorations={}
    for op,a in ops:
        if op==72 and len(a)==4 and a[2]==11:decorations.setdefault(a[0],{})[a[1]]=a[3]
    blocks=[sid for sid,ds in decorations.items() if ds=={0:0,1:1,2:3,3:4} and any(op==71 and a==[sid,2] for op,a in ops)]
    assert len(blocks)==1,blocks
    sid=blocks[0];members=structs[sid];assert len(members)==4
    pos=members[0];assert pos in vecs and vecs[pos][1]==4 and floats[vecs[pos][0]]==32
    scalar=vecs[pos][0]
    roots=[(i,a) for i,(op,a) in enumerate(ops) if op==59 and ptrs.get(a[0])==(3,sid)]
    assert len(roots)==1;root_i,root_a=roots[0];assert len(root_a)==3 and root_a[2]==3
    root=root_a[1];ep=[(i,a) for i,(op,a) in enumerate(ops) if op==15]
    assert len(ep)==1;ep_i,ep_a=ep[0];assert ep_a[0]==0
    eend=string_end(ep_a,2);assert root in ep_a[eend:] and ep_a[eend:].count(root)==1
    ep_name=b''.join(struct.pack('<I',x) for x in ep_a[2:eend]).split(b'\0')[0].decode();assert ep_name=='main'
    whole={};components={};position_ptr=None
    for i,(op,a) in enumerate(ops):
        if op==65 and len(a)>=4 and a[2]==root:
            assert constants.get(a[3])==0,('non-Position block member',a)
            if len(a)==4:
                assert ptrs[a[0]]==(3,pos)
                if position_ptr is not None:assert position_ptr==a[0]
                position_ptr=a[0];whole[a[1]]=i
            else:
                assert len(a)==5 and constants.get(a[4],99) in range(4) and ptrs[a[0]]==(3,scalar),('component access',a)
                components[a[1]]=i
    assert position_ptr is not None and whole
    ptr_i=next(i for i,(op,a) in enumerate(ops) if op==32 and a[0]==position_ptr)
    # The original Output vec4 pointer type is often declared later.
    # Move that exact declaration forward (its element type already exists).
    # Independent disassembly ID-use proof: no other instruction may
    # read the aggregate pointer; no non-Position member is ever used.
    root_lines=original_text_ids(asm,root)
    root_allowed=[l for l in root_lines if re.match(r'^(?:OpName\s+%'+str(root)+r'\b|OpEntryPoint\s+Vertex\b|%'+str(root)+r'\s*=\s*OpVariable\b|%\d+\s*=\s*OpAccessChain\s+%\d+\s+%'+str(root)+r'\b)',l)]
    assert len(root_lines)==len(root_allowed)==2+len(whole)+len(components)+sum(op==5 and a[0]==root for op,a in ops),(root_lines,root_allowed)
    for chain in whole:
        lines=original_text_ids(asm,chain)
        allowed=[l for l in lines if re.match(r'^(?:%'+str(chain)+r'\s*=\s*OpAccessChain\b|OpStore\s+%'+str(chain)+r'\b|%\d+\s*=\s*OpLoad\s+%\d+\s+%'+str(chain)+r'\b)',l)]
        assert len(lines)==len(allowed) and len(lines)>=2,(chain,lines,allowed)
    # All untouched input instructions retain original words, including
    # original arithmetic, original uniform layout, other stage I/O,
    # original constants, and all source and debug instructions.
    result=[];edits=[];store_proof=[];inserted=False
    for i,(op,a) in enumerate(ops):
        b=list(a)
        if not inserted and op in (19,20,21,22,23,24,25,26,27,28,29,30,31,32,33):
            result.append((71,[root,11,0]));edits.append({'insert_before':i,'decoration':[root,11,0]});inserted=True
        if i==ptr_i and ptr_i>root_i:
            continue
        if i==ep_i:b=a[:2]+string_words(entry)+a[eend:]
        elif i==root_i:
            if ptr_i>root_i:
                result.append(ops[ptr_i]);edits.append({'moved_exact_type_declaration':ptr_i,'before':root_i,'instruction':ops[ptr_i]})
            b=[position_ptr,root,3]
        elif i in whole.values():
            edits.append({'removed':i,'instruction':[op,a],'replacement_root':root});continue
        elif i in components.values():b=a[:3]+a[4:]
        elif op==62 and a[0] in whole:
            b=[root]+a[1:];store_proof.append({'instruction':i,'old_pointer':a[0],'new_pointer':root,'value_id':a[1],'unchanged_operands':a[1:]})
        elif op==61 and len(a)>=3 and a[2] in whole:
            b=a[:2]+[root]+a[3:];store_proof.append({'instruction':i,'old_pointer':a[2],'new_pointer':root,'result_id':a[1],'unchanged_operands':a[:2]+a[3:]})
        if b!=a:edits.append({'changed':i,'opcode':op,'old':a,'new':b})
        result.append((op,b))
    assert inserted and store_proof
    # Independent binary round trip confirms no hidden assembler edits.
    outdata=encode(h,result);rh,rops=decode(outdata);assert rh==h and rops==result
    allowed_opcodes={15,59,65,61,62};assert all(e.get('opcode',65) in allowed_opcodes for e in edits)
    assert len(result)==len(ops)+1-len(whole)
    return outdata,{'root':root,'old_struct':sid,'position_vector_type':pos,'position_pointer_type':position_ptr,'original_entry':ep_name,'new_entry':entry,'other_builtin_members_unused':True,'whole_accesses':len(whole),'component_accesses':len(components),'original_instruction_count':len(ops),'variant_instruction_count':len(result),'edits':edits,'preserved_load_store_dataflow':store_proof,'root_uses_from_disassembly':root_lines}
