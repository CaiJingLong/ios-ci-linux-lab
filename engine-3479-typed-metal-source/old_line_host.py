#!/usr/bin/env python3
"""Controlled CPU execution of real candidate Line shader bodies, not Metal GPU."""
import os,pathlib,re,subprocess
t=pathlib.Path(os.environ['RUNNER_TEMP']);o=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'lab-output/old-line'
def strip(ir):
    out=[]
    for l in ir.splitlines():
        if l.startswith(('!','target datalayout','target triple','attributes #')):continue
        out.append(re.sub(r'\s+#\d+(?=\s|$)','',l))
    return 'target triple = "x86_64-pc-linux-gnu"\n'+'\n'.join(out)
def function_arg_loads():
    lines=[' %p0 = load <2 x float>, ptr %input, align 4']
    for k in range(1,5):
        lines+=[f' %a{k} = getelementptr i8, ptr %input, i64 {8+12*(k-1)}',f' %p{k} = load <3 x float>, ptr %a{k}, align 4']
    return '\n'.join(lines)
params='<2 x float> %p0, '+', '.join(f'<3 x float> %p{k}' for k in range(1,5))
v=strip((o/'line.vert.ll').read_text())
v+='\ndefine void @vertex_probe(ptr %input, ptr %buf, ptr %out) {\n'+function_arg_loads()+'\n %m = addrspacecast ptr %buf to ptr addrspace(2)\n %r = call %ret_main_ty @imp_line_vertex_main('+params+', ptr addrspace(2) %m)\n'
for k,(typ,off) in enumerate([('<2 x float>',0)]+[('<3 x float>',8+12*i) for i in range(4)]+[('<4 x float>',56)]):
    v+=f' %v{k} = extractvalue %ret_main_ty %r, {k}\n %dst{k} = getelementptr i8, ptr %out, i64 {off}\n store {typ} %v{k}, ptr %dst{k}, align 4\n'
v+=' ret void\n}\n'
f=strip((o/'line.frag.ll').read_text())
# Actual intrinsic shims are controlled host-only reference arithmetic and sampling,
# preserving original function's actual call signatures. No GPU behavior asserted.
implement=['air.dot.v2f32','air.dot.v3f32','air.any.v4i1','air.sample_texture_2d.v4f32']
f='\n'.join(l for l in f.splitlines() if not (l.startswith('declare ') and any('@'+n+'(' in l for n in implement)))
for n in (2,3):
    f+=f'\ndefine float @air.dot.v{n}f32(<{n} x float> %a, <{n} x float> %b) {{\n'
    for i in range(n):f+=f' %x{i} = extractelement <{n} x float> %a, i32 {i}\n %y{i} = extractelement <{n} x float> %b, i32 {i}\n %m{i} = fmul float %x{i}, %y{i}\n'
    f+=' %s1 = fadd float %m0, %m1\n'
    if n==3:f+=' %s2 = fadd float %s1, %m2\n'
    f+=f' ret float %s{n-1}\n}}\n'
f+='''
define i1 @air.any.v4i1(<4 x i1> %a) {
 %a0=extractelement <4 x i1> %a,i32 0
 %a1=extractelement <4 x i1> %a,i32 1
 %a2=extractelement <4 x i1> %a,i32 2
 %a3=extractelement <4 x i1> %a,i32 3
 %r0=or i1 %a0,%a1
 %r1=or i1 %a2,%a3
 %r=or i1 %r0,%r1
 ret i1 %r
}
declare void @sample_probe(ptr,ptr,float,float,i32,i32,i32,i32,float,i32,ptr)
define <4 x float> @air.sample_texture_2d.v4f32(ptr addrspace(1) %tex,ptr addrspace(2) %smp,<2 x float> %uv,i1 %norm,<2 x i32> %off,i1 %lod,float %bias,i32 %access) {
 %t=addrspacecast ptr addrspace(1) %tex to ptr
 %s=addrspacecast ptr addrspace(2) %smp to ptr
 %x=extractelement <2 x float> %uv,i32 0
 %y=extractelement <2 x float> %uv,i32 1
 %n=zext i1 %norm to i32
 %ox=extractelement <2 x i32> %off,i32 0
 %oy=extractelement <2 x i32> %off,i32 1
 %l=zext i1 %lod to i32
 %dst=alloca <4 x float>,align 16
 call void @sample_probe(ptr %t,ptr %s,float %x,float %y,i32 %n,i32 %ox,i32 %oy,i32 %l,float %bias,i32 %access,ptr %dst)
 %v=load <4 x float>,ptr %dst,align 16
 ret <4 x float> %v
}
'''
f+='\ndefine void @fragment_probe(ptr %input,ptr %buf,ptr %tex,ptr %smp,ptr %out) {\n'+function_arg_loads()+'\n %m=addrspacecast ptr %buf to ptr addrspace(2)\n %tx=addrspacecast ptr %tex to ptr addrspace(1)\n %sm=addrspacecast ptr %smp to ptr addrspace(2)\n %r=call %ret_main_ty @imp_line_fragment_main('+params+',ptr addrspace(2) %m,ptr addrspace(1) %tx,ptr addrspace(2) %sm)\n %c=extractvalue %ret_main_ty %r,0\n store <4 x float> %c,ptr %out,align 4\n ret void\n}\n'
(t/'line-vertex-host.ll').write_text(v);(t/'line-fragment-host.ll').write_text(f)
host=pathlib.Path(__file__).with_name('old_line_host.c')
exe=t/'old-line-host';q=subprocess.run(['clang','-O0',t/'line-vertex-host.ll',t/'line-fragment-host.ll',host,'-lm','-o',exe],capture_output=True,text=True)
(o/'host-build.log').write_text(q.stdout+q.stderr);assert q.returncode==0,q.stderr
q=subprocess.run([exe],capture_output=True,text=True,timeout=45);(o/'host-run.log').write_text(q.stdout+q.stderr);print(q.stdout,flush=True);assert q.returncode==0,q.stderr
