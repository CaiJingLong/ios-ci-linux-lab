//! Test-only independent typed AIR and MTLB public ABI audit (not Apple GPU).
use metal2vulkan_air::{budget::{Budget,Meter},container::{parse,Library},decode};
use std::{env,fs};
fn inspect(new: &[u8], old: &[u8], entry: &str) -> Result<(),String> {
    let nl=parse(new).map_err(|e|format!("candidate container: {e}"))?;
    let ol=parse(old).map_err(|e|format!("baseline container: {e}"))?;
    let Library::Metallib(n)=nl else{return Err("candidate not MTLB".into())};
    let Library::Metallib(o)=ol else{return Err("baseline not MTLB".into())};
    if n.functions.len()!=1||o.functions.len()!=1{return Err("not one exact original entry".into())}
    let f=&n.functions[0];let b=&o.functions[0];
    if f.name!=entry||b.name!=entry||f.stage!=b.stage||f.air_version!=b.air_version||
       f.language_version!=b.language_version||f.public!=b.public{
        return Err("candidate original name/stage/versions/public tags mismatch".into())
    }
    let mut meter=Meter::new(&Budget::standard());
    let mut d=decode(f.bitcode,&mut meter).map_err(|e| format!("strict AIR decode: {e}"))?;
    d.abi.check_container(&d.module,f,&mut meter).map_err(|e|format!("strict AIR container crosscheck: {e}"))?;
    Ok(())
}
fn main(){
    let args:Vec<String>=env::args().collect();
    let list=fs::read_to_string(&args[1]).expect("audit inventory");
    let mut pass=0;let mut fail=0;
    for l in list.lines(){
        let cols:Vec<&str>=l.split('\t').collect();assert_eq!(cols.len(),3);
        let a=fs::read(cols[1]).expect("candidate byte file");let b=fs::read(cols[2]).expect("baseline byte file");
        match inspect(&a,&b,cols[0]){
            Ok(())=>{pass+=1;println!("PASS\t{}",cols[0]);}
            Err(e)=>{fail+=1;println!("REFUSAL\t{}\t{}",cols[0],e);}
        }
    }
    println!("SUMMARY\tpass={pass}\tfail={fail}\tApple_GPU_verified=false");
}
