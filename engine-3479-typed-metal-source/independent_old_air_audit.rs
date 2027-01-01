//! Independent old-source AIR/container cross-check. Old stock tags were checked separately.
use metal2vulkan_air::{budget::{Budget,Meter},container::{parse,Library},decode};
use std::{env,fs};
fn inspect(input:&[u8], entry:&str)->Result<(),String>{
 let lib=parse(input).map_err(|e| format!("container: {e}"))?;
 let Library::Metallib(m)=lib else{return Err("not MTLB".into())};
 if m.functions.len()!=1{return Err("not single entry".into())}
 let f=&m.functions[0];
 if f.name!=entry{return Err("entry mismatch".into())}
 let mut meter=Meter::new(&Budget::standard());
 let mut d=decode(f.bitcode,&mut meter).map_err(|e|format!("strict AIR decode: {e}"))?;
 d.abi.check_container(&d.module,f,&mut meter).map_err(|e|format!("strict container: {e}"))?;
 Ok(())
}
fn main(){
 let args:Vec<String>=env::args().collect();let list=fs::read_to_string(&args[1]).expect("rows");
 let mut pass=0;let mut fail=0;
 for l in list.lines(){
  let cols:Vec<&str>=l.split('\t').collect();assert_eq!(cols.len(),2);
  let data=fs::read(cols[1]).expect("entry bytes");
  match inspect(&data,cols[0]){Ok(())=>{pass+=1;println!("PASS\t{}",cols[0]);}
    Err(e)=>{fail+=1;println!("REFUSAL\t{}\t{}",cols[0],e);}}
 }
 println!("SUMMARY\tpass={pass}\tfail={fail}\tApple_GPU_verified=false");
}
