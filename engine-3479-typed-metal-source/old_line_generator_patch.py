#!/usr/bin/env python3
"""Narrow old 3.47.9 line shader support, exact original measured v/e attribute ABI."""
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
def one(old,new):
    global s
    assert s.count(old)==1,(old[:100],s.count(old))
    s=s.replace(old,new)
one("  bool wideNativeVertex() const {", """  bool oldLineVertex() const {return options_.legacyEntityProfile && options_.nativeVaryingNames && model_==spv::ExecutionModelVertex && options_.entryPoint=="imp_line_vertex_main";}
  bool oldLineFragmentName() const {return options_.legacyEntityProfile && options_.nativeVaryingNames && options_.entryPoint=="imp_line_fragment_main";}
  bool oldLineFragment() const {return oldLineFragmentName() && model_==spv::ExecutionModelFragment;}
  bool wideNativeVertex() const {""")
a=s.index("  bool wideNativeVertex() const {");b=s.index("  bool legacySSBOName()",a)
q=s[a:b];assert q.count('options_.entryPoint=="imp_shadow_vertices_vertex_main");')==1
q=q.replace('options_.entryPoint=="imp_shadow_vertices_vertex_main");','options_.entryPoint=="imp_shadow_vertices_vertex_main" || oldLineVertex());');s=s[:a]+q+s[b:]
one('(legacyTextureGradientName()||legacyExternalTexture()||legacyUberTexture());','(legacyTextureGradientName()||legacyExternalTexture()||legacyUberTexture()||oldLineFragmentName());')
one('(legacyGeometryName() || legacyTextureGradientName() || legacyExternalTexture() || legacySSBOName() || legacyUberTexture() || legacyComplexRSE() || legacyStripZero())',
    '(legacyGeometryName() || legacyTextureGradientName() || legacyExternalTexture() || legacySSBOName() || legacyUberTexture() || legacyComplexRSE() || legacyStripZero() || oldLineFragmentName())')
old='''        const bool f4=t==v4f32_, scalar=t==f32_;
        const bool porter=options_.entryPoint=="imp_porter_duff_blend_vertex_main", shadow=options_.entryPoint=="imp_shadow_vertices_vertex_main";
        if (!directBindings() || d.flat || d.centroid || d.noperspective || d.sample ||
            (!wide && (location!=0 || t!=m_.vecTy(f32_,2) || inputs.size()!=1)) ||
            (wide && (location>=inputs.size() || inputs.size()>3 || (t!=m_.vecTy(f32_,2) && !f4 && !(shadow && scalar && location==1)) ||
               (f4 && !((options_.entryPoint=="imp_fast_gradient_vertex_main" && location==1) || (porter && location==2))) ||
               !originalNames_.count(var) || originalNames_.at(var).empty())))
          fail("unsupported native vertex attribute layout");'''
new='''        const bool f4=t==v4f32_, scalar=t==f32_, f3=t==m_.vecTy(f32_,3);
        const bool porter=options_.entryPoint=="imp_porter_duff_blend_vertex_main", shadow=options_.entryPoint=="imp_shadow_vertices_vertex_main";
        if(oldLineVertex()){
          const char* names[]={"position","e0","e1","e2","e3"};
          if(!directBindings() || inputs.size()!=5 || location>=5 || d.flat || d.centroid || d.noperspective || d.sample ||
             (location==0?t!=m_.vecTy(f32_,2):!f3) || !originalNames_.count(var) || originalNames_.at(var)!=names[location])
            fail("old Line vertex attribute does not match measured five locations and float2/float3 source ABI");
        }
        else if (!directBindings() || d.flat || d.centroid || d.noperspective || d.sample ||
            (!wide && (location!=0 || t!=m_.vecTy(f32_,2) || inputs.size()!=1)) ||
            (wide && (location>=inputs.size() || inputs.size()>3 || (t!=m_.vecTy(f32_,2) && !f4 && !(shadow && scalar && location==1)) ||
               (f4 && !((options_.entryPoint=="imp_fast_gradient_vertex_main" && location==1) || (porter && location==2))) ||
               !originalNames_.count(var) || originalNames_.at(var).empty())))
          fail("unsupported native vertex attribute layout");'''
one(old,new)
one('S(f4?"float4":scalar?"float":"float2")','S(f4?"float4":f3?"float3":scalar?"float":"float2")')
one('uint8_t(f4?6:scalar?3:4)','uint8_t(f4?6:f3?5:scalar?3:4)')
old='''    if (options_.nativeVaryingNames &&
          ((legacyPorter()'''
new='''    if(oldLineFragment()){
      const char* names[]={"v_position","v_e0","v_e1","v_e2","v_e3"};
      if(inputs.size()!=5 || location>=5 || (location==0?t!=m_.vecTy(f32_,2):t!=m_.vecTy(f32_,3)) ||
         d.flat || d.centroid || d.noperspective || d.sample || pulled_.count(var) ||
         !originalNames_.count(var) || originalNames_.at(var)!=names[location])
        fail("old Line fragment varying ABI mismatch");
    }
    else if (options_.nativeVaryingNames &&
          ((legacyPorter()'''
one(old,new)
old='''      if (directBindings() && (!options_.nativeVaryingNames || !stored_[var] ||
            !originalNames_.count(var) || originalNames_.at(var).empty() ||'''
new='''      if(oldLineVertex()){
        const char* names[]={"v_position","v_e0","v_e1","v_e2","v_e3"};
        if(outputs.size()!=5 || location>=5 || !stored_[var] || (location==0?t!=m_.vecTy(f32_,2):t!=m_.vecTy(f32_,3)) ||
           !originalNames_.count(var) || originalNames_.at(var)!=names[location])fail("old Line native varying output ABI mismatch");
      }
      else if (directBindings() && (!options_.nativeVaryingNames || !stored_[var] ||
            !originalNames_.count(var) || originalNames_.at(var).empty() ||'''
one(old,new)
old='''        if(legacyExternalTexture()) {
          bytes=12;align=4;'''
new='''        if(oldLineFragment()){
          bytes=32;align=16;fields={{0,16,v4f32_,"float4","color"},{16,4,f32_,"float","cap_type"}};
        } else if(legacyExternalTexture()) {
          bytes=12;align=4;'''
one(old,new)
# Typed UBO actual source representation only, same safe rule already validated for 3.50.3.
f=s.index('void Translator::addDirectResourceArg(')
a=s.index('case spv::StorageClassUniform:',f);b=s.index('case spv::StorageClassPushConstant:',a)
part=s[a:b];assert part.count('m_.ptrTy(i8_,2)')>=7
part=part.replace('m_.ptrTy(i8_,2)','m_.ptrTy(options_.legacyEntityProfile ? llvmType(pt.elem) : i8_,2)')
part=part.replace('m_.ptrTy(i8_, 2)','m_.ptrTy(options_.legacyEntityProfile ? llvmType(pt.elem) : i8_,2)')
s=s[:a]+part+s[b:]
one('  Value* addr = p.ptr;\n  bool zero =','  Value* addr = p.ptr;\n  if (addr->type != m_.ptrTy(i8_, p.addrSpace)) addr = b_->cast(BitCast, addr, m_.ptrTy(i8_, p.addrSpace));\n  bool zero =')
p.write_text(s)
