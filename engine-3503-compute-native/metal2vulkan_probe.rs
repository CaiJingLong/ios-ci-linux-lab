// Independent test harness. Uses public metal2vulkan runtime API, not linked into Flutter.
// Real input is our previously verified three-entry source-generated metallib.
use metal2vulkan_runtime::{Library, Device, DeviceOptions, Instance, MemoryClass, Buffer,
    ComputePipelineDescriptor, FunctionDescriptor, StageSource, DispatchType};
fn check_dispatch(
    dev: &Device, lib: &Library, name: &str, groups: [u32;3], local: [u32;3],
    input: Option<&[u32]>, expected: &[u32]
) -> Result<(usize,usize), String> {
    let fun=lib.function(name).map_err(|e|format!("library function: {e:?}"))?;
    let desc=ComputePipelineDescriptor::new(StageSource::Function(FunctionDescriptor::new(fun)));
    let state=dev.new_compute_pipeline_state(&desc,|samplers|{
        assert!(samplers.is_empty());Ok(Vec::new())
    }).map_err(|e|format!("actual AIR compute pipeline: {e:?}"))?;
    let requested=local.iter().product::<u32>();
    if requested>state.max_total_threads_per_threadgroup(){
        return Err(format!("actual Vulkan runtime limit {} < requested {}; no dispatch",state.max_total_threads_per_threadgroup(),requested));
    }
    println!("STATE name={name} max_group={} required_group={:?} precise_notes={:?}",
        state.max_total_threads_per_threadgroup(),state.required_threads_per_threadgroup(),state.precision_notes());
    let queue=dev.new_command_queue(1).map_err(|e|format!("queue: {e:?}"))?;
    let len=(expected.len()+2)*4;
    let output_block=dev.take_block(MemoryClass::Shared,len as u64).map_err(|e|format!("output block: {e:?}"))?;
    let output=dev.new_buffer(output_block.id,0,len as u64,Some(0)).map_err(|e|format!("output buffer: {e:?}"))?;
    let input_block=if let Some(v)=input {Some(dev.take_block(MemoryClass::Shared,(v.len()*4) as u64).map_err(|e|format!("input block: {e:?}"))?)}else{None};
    let input_buffer=if let (Some(v),Some(block))=(input,&input_block){
        let buf=dev.new_buffer(block.id,0,(v.len()*4) as u64,Some(0)).map_err(|e|format!("input buffer: {e:?}"))?;
        let ptr=buf.contents().ok_or("input not shared")?.cast::<u32>().as_ptr();
        // The created shared buffer's exact byte length is v.len()*4.
        unsafe{std::ptr::copy_nonoverlapping(v.as_ptr(),ptr,v.len())};
        Some(buf)
    }else{None};
    let outptr=output.contents().ok_or("output not shared")?.cast::<u32>().as_ptr();
    // Exactly expected.len()+2 native u32 words.
    unsafe{std::slice::from_raw_parts_mut(outptr,expected.len()+2).fill(0xaabb_ccdd)};
    let command=queue.command_buffer().map_err(|e|format!("command buffer: {e:?}"))?;
    let mut encoder=command.compute_command_encoder(DispatchType::Serial).map_err(|e|format!("compute encoder: {e:?}"))?;
    encoder.set_compute_pipeline_state(&state).map_err(|e|format!("set state: {e:?}"))?;
    let slot=if let Some(buf)=&input_buffer {
        encoder.set_buffer(Some(buf),0,0).map_err(|e|format!("set input: {e:?}"))?;1
    }else{0};
    // One guard word ahead of the data, verified after execution.
    encoder.set_buffer(Some(&output),4,slot).map_err(|e|format!("set output: {e:?}"))?;
    encoder.dispatch_threadgroups(groups,local).map_err(|e|format!("dispatch: {e:?}"))?;
    encoder.end_encoding();
    command.commit().map_err(|e|format!("commit: {e:?}"))?;
    command.wait_until_completed().map_err(|e|format!("wait: {e:?}"))?;
    if let Some(e)=command.error(){return Err(format!("command error: {e:?}"))}
    println!("DISPATCH name={name} groups={groups:?} threads={local:?} status={:?}",command.status());
    let received=unsafe{std::slice::from_raw_parts(outptr,expected.len()+2)};
    if received[0]!=0xaabb_ccdd||received[expected.len()+1]!=0xaabb_ccdd{return Err("guard changed".into())}
    if let Some((i,(want,got)))=expected.iter().zip(&received[1..=expected.len()]).enumerate().find(|(_, (a,b))|a!=b){
        return Err(format!("actual Vulkan value mismatch at {i}: expected {want}, got {got}"))
    }
    if let (Some(v),Some(buf))=(input,&input_buffer){
        let ptr=buf.contents().ok_or("input not shared")?.cast::<u32>().as_ptr();
        if unsafe{std::slice::from_raw_parts(ptr,v.len())}!=v{return Err("input changed".into())}
    }
    Ok((expected.len(),2))
}
fn main()->Result<(),String>{
    let input=std::env::args().nth(1).ok_or("metallib path")?;
    let b=std::fs::read(input).map_err(|e|e.to_string())?;
    assert!(b.starts_with(b"MTLB"));
    assert!(Library::parse(&b[..b.len()-1]).is_err(),"truncated actual metallib accepted");
    let lib=Library::parse(&b).map_err(|e|format!("exact MTLB parse: {e:?}"))?;
    println!("ACTUAL_METALLIB_PARSE pass bytes={} and truncated negative rejected",b.len());
    let instance=Instance::new(&[]).map_err(|e|format!("Vulkan instance: {e:?}"))?;
    let physical=instance.physical_devices().map_err(|e|format!("physical devices: {e:?}"))?;
    let cpu=physical.iter().find(|p|{
        let (_,i)=instance.raw();
        let props=unsafe{i.get_physical_device_properties(p.raw())};
        let name=unsafe{std::ffi::CStr::from_ptr(props.device_name.as_ptr())}.to_string_lossy();
        println!("PHYSICAL_VULKAN name={name} type={:?} api={:#x}",props.device_type,props.api_version);
        props.device_type==ash::vk::PhysicalDeviceType::CPU
    }).ok_or("no CPU software Vulkan device; not a hardware GPU test")?;
    let dev=Device::new(cpu,DeviceOptions::default()).map_err(|e|format!("actual CPU Vulkan device below runtime floor or create failure: {e:?}"))?;
    let mut passes=0;let mut values=0;let mut guards=0;let mut fails=0;
    for (name,groups,local,input,output) in [
        ("imp_threadgroup_sizing_test_compute_main",[64,1,1],[32,1,1],None,(0..2048u32).collect::<Vec<_>>()),
        ("imp_compute_3d_test_compute_main",[3,2,1],[2,3,4],None,(0..144u32).collect()),
        ("imp_compute_3d_test_compute_main",[2,2,3],[2,3,4],None,(0..288u32).collect()),
        ("imp_prefix_sum_test_compute_main",[1,1,1],[1024,1,1],Some(vec![5,1,2,3,4,5]),vec![1,3,6,10,15]),
        ("imp_prefix_sum_test_compute_main",[1,1,1],[1024,1,1],Some(std::iter::once(1023).chain(1..=1023u32).collect()),(1..=1023u32).map(|i|i*(i+1)/2).collect()),
    ] {
        match check_dispatch(&dev,&lib,name,groups,local,input.as_deref(),&output){
            Ok((n,g))=>{println!("ACTUAL_SOFTWARE_VULKAN_MATCH {name} output={n} guards={g}");passes+=1;values+=n;guards+=g;}
            Err(e)=>{println!("ACTUAL_SOFTWARE_VULKAN_REFUSAL_OR_FAILURE {name} {e}");fails+=1;}
        }
    }
    println!("ACTUAL_SOFTWARE_VULKAN_SUMMARY passes={passes} failures={fails} values={values} guard_words={guards} Apple_GPU_verified=false");
    if passes==0 {return Err("no actual software Vulkan result".into())}
    Ok(())
}
