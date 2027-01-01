#!/usr/bin/env python3
"""Use exact verified Modern source generator; repair typed AIR buffer args,
not resource metadata or arithmetic. Reflected ColorPoint runtime-array stride32
has one ABI descriptor element in the original MSL, NOT an access bound."""
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
start=s.index("case spv::StorageClassStorageBuffer:")
# target the exact legacySSBO branch only (there may be another generic branch).
a=s.index("if(legacySSBO()) {",start)
b=s.index("bufferArg(binding(var).buffer, 1, memberDecor_[pt.elem].nonWritable || d.nonWritable);",a)
part=s[a:b]
assert 'decor_[arr].stride!=32' in part and 'cm.offset.at(0)!=0||cm.offset.at(1)!=16' in part and 'cm.offset.at(2)!=20' in part and 'stored_[var]' in part
old='argOfInput_[var]=int(addArg(m_.ptrTy(i8_,1),{S("air.buffer")'
assert part.count(old)==1
new='''// Exact source MSL ColorPoint declaration: reflected field types and
        // explicit final padding, preserving the original stride32/align16.
        std::vector<Type*> typedFields;
        for(auto member:c.members)typedFields.push_back(llvmType(member));
        typedFields.push_back(m_.arrayTy(i8_,lin?8:12));
        Type* colorPoint=m_.literalStructTy(typedFields);
        // MSL's descriptor colors[1] is its ABI pointee shape only.
        // All runtime storage offsets and length checks remain the original.
        Type* colorData=m_.literalStructTy({m_.arrayTy(colorPoint,1)});
        argOfInput_[var]=int(addArg(m_.ptrTy(colorData,1),{S("air.buffer")'''
s=s[:a]+part.replace(old,new)+s[b:]
a=s.index("case spv::StorageClassUniform:",a);b=s.index("if(legacyGeometry()) {",a);part=s[a:b]
old='argOfInput_[var]=int(addArg(m_.ptrTy(i8_,2),{S("air.buffer")'
assert part.count(old)==1 and 'SSBO FragInfo type/offset' in part
s=s[:a]+part.replace(old,'argOfInput_[var]=int(addArg(m_.ptrTy(llvmType(pt.elem),2),{S("air.buffer")')+s[b:]
old='  Value* addr = p.ptr;\n  bool zero ='
assert s.count(old)==1
s=s.replace(old,'  Value* addr = p.ptr;\n  if (addr->type != m_.ptrTy(i8_, p.addrSpace)) addr = b_->cast(BitCast, addr, m_.ptrTy(i8_, p.addrSpace));\n  bool zero =')
p.write_text(s)
