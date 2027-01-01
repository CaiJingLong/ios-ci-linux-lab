#!/usr/bin/env python3
import hashlib,json,os,pathlib,re,struct,subprocess,sys
src,out=map(pathlib.Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
names=['compute_3d_test.comp','prefix_sum_test.comp','threadgroup_sizing_test.comp']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
summary=json.loads((src/'summary.json').read_text())
assert summary['individual_modern_structural_candidates']==3
records=summary['records'];assert [r['shader'] for r in records]==names
expect=['36b402cf594cb8b9c92e8183654f9a0b09cca943e1d21f6e6cecb4139946ca30','b40972543b68262b1a3f9a1eada22116df1fb68faa617f119d69da2c62b7f9f9','6558da20e9af4ae752dda85c46d0092043f47aaaefad3f508d68ffb0be2d8a47']
host=[]
for n,r,h in zip(names,records,expect):
    air=src/(n+'.air');assert sha(air)==r['air_sha256']==h
    ll=out/(n+'.dis.ll')
    subprocess.run([os.environ['AIR_LLVM_DIS'],str(air),'-o',str(ll)],check=True,timeout=20)
    ir=ll.read_text();assert 'target triple = "air64_v27-apple-ios18.0.0"' in ir
    decl=re.search(r'(?ms)^define void @'+re.escape(r['entry'])+r'\([^\n]*\) #0 \{\n.*?^\}',ir)
    assert decl
    fn=decl.group(0);body_before=fn[fn.index('\n'):]
    fn=fn.replace('ptr addrspace(1)','ptr').replace('ptr addrspace(3)','ptr').replace('@air.wg.barrier','@host_barrier')
    # Keep actual executable body byte-for-byte apart from address spaces and barrier
    # call target; all instructions, branch structure and scalar constants preserved.
    inverse=body_before.replace('ptr addrspace(1)','ptr').replace('ptr addrspace(3)','ptr').replace('@air.wg.barrier','@host_barrier')
    assert fn[fn.index('\n'):]==inverse and 'addrspace(' not in fn
    attr=re.search(r'^attributes #0 = \{.*\}$',ir,re.M).group(0)
    add=''
    if n==names[1]:
        g=re.search(r'^(@wg\d+) = internal unnamed_addr addrspace\(3\) global \[1024 x i32\] undef, align 16$',ir,re.M)
        assert g and 'air.wg.barrier(i32 2, i32 1)' in body_before
        add=g.group(0).replace(' addrspace(3)','')+'\n'
        add+='declare void @host_barrier(i32,i32)\ndefine ptr @host_shared() { ret ptr '+g.group(1)+' }\n'
    text='target triple = "x86_64-pc-linux-gnu"\n'+add+fn+'\n'+attr+'\n'
    (out/(n+'.host.ll')).write_text(text)
    host.append({'shader':n,'air_sha256':h,'actual_instruction_body_sha256':hashlib.sha256(body_before.encode()).hexdigest(),'host_body_sha256':hashlib.sha256(inverse.encode()).hexdigest(),'host_transform':'address spaces only; workgroup barrier call replaced by cooperative host phase synchronization' if add else 'address spaces only'})
(out/'host-transform-provenance.json').write_text(json.dumps(host,indent=2)+'\n')
