import pathlib,re,sys,json
root=pathlib.Path(sys.argv[1])
def body(file,name):
 s=file.read_text();m=re.search(r'struct\s+'+name+r'\s*\{([\s\S]*?)\n\};',s);assert m
 text=re.sub(r'/\*[\s\S]*?\*/','',m.group(1))
 fields=re.findall(r'\b(\w+)\s+(\w+)\s*;',text)
 assert fields
 return fields
records={}
for f,n,count in [('task_info.h','task_vm_info',48),('thread_info.h','thread_basic_info',8)]:
 a=body(root/'isim'/f,n);b=body(root/'xnu'/f,n)
 assert a==b and len(a)==count,(f,a,b)
 records[n]=a
for p in ('isim','xnu'):
 h=(root/p/'task_info.h').read_text()
 assert '#pragma pack(push, 4)' in h and '#pragma pack(pop)' in h
def number(f,key):
 m=re.search(r'^#define\s+'+key+r'\s+([0-9a-fA-Fx]+)\b',f.read_text(),re.M);assert m,(f,key);return int(m.group(1),0)
for file,key,value in [('task_info.h','TASK_VM_INFO',22),('thread_info.h','THREAD_BASIC_INFO',3),('thread_info.h','TH_USAGE_SCALE',1000),('message.h','MACH_SEND_TIMEOUT',0x10),('message.h','MACH_SEND_TIMED_OUT',0x10000004),('message.h','MACH_SEND_INVALID_DEST',0x10000003)]:
 assert number(root/'isim'/file,key)==number(root/'xnu'/file,key)==value
t=(root/'xnu/task.defs').read_text();assert re.search(r'task_threads\(\s*target_task\s*:\s*task_inspect_t;\s*#endif\s*out\s+act_list\s*:\s*thread_act_array_t\)',t)
assert re.search(r'task_info\(\s*target_task\s*:\s*task_name_t;\s*flavor\s*:\s*task_flavor_t;\s*out\s+task_info_out\s*:\s*task_info_t,\s*CountInOut\)',t)
t=(root/'xnu/thread_act.defs').read_text();assert re.search(r'thread_info\(\s*target_act\s*:\s*thread_inspect_t;\s*flavor\s*:\s*thread_flavor_t;\s*out\s+thread_info_out\s*:\s*thread_info_t,\s*CountInOut\)',t)
t=(root/'xnu/vm_map.defs').read_text();assert re.search(r'PREFIX\(vm_deallocate\)\(\s*target_task\s*:\s*vm_task_entry_t;\s*address\s*:\s*vm_address_t;\s*size\s*:\s*vm_size_t\)',t)
(root/'source-abi-proof.json').write_text(json.dumps({'matching_public_Mach_struct_fields':records,'task_size':372,'thread_size':40,'fields_and_pack_exact':True,'public_MIG_contract_checked':True,'runtime_behavior':'not established'},indent=2)+'\n')
width={'integer_t':4,'mach_vm_size_t':8,'mach_vm_address_t':8,'int64_t':8,'uint64_t':8,'time_value_t':8,'policy_t':4}
checks=[]
for n,fields in records.items():
 off=0
 for t,name in fields:
  checks.append(f'static_assert(offsetof({n}_data_t, {name})=={off});')
  off+=width[t]
 checks.append(f'static_assert(sizeof({n}_data_t)=={off});')
fixture="""#include <mach/mach.h>
#include <stddef.h>
#include <type_traits>
static_assert(sizeof(integer_t)==4 && sizeof(natural_t)==4 && sizeof(mach_msg_type_number_t)==4);
static_assert(sizeof(task_t)==4 && sizeof(thread_t)==4 && sizeof(vm_address_t)==8 && sizeof(vm_size_t)==8);
static_assert(sizeof(mach_vm_size_t)==8 && sizeof(mach_vm_address_t)==8);
static_assert(alignof(task_vm_info_data_t)==4 && alignof(thread_basic_info_data_t)==4);
static_assert(TASK_VM_INFO==22 && TASK_VM_INFO_COUNT==93);
static_assert(THREAD_BASIC_INFO==3 && THREAD_BASIC_INFO_COUNT==10 && TH_USAGE_SCALE==1000);
static_assert(MACH_SEND_TIMEOUT==0x10 && MACH_SEND_TIMED_OUT==0x10000004 && MACH_SEND_INVALID_DEST==0x10000003);
static_assert(std::is_same_v<decltype(&task_threads), kern_return_t(*)(task_inspect_t,thread_act_array_t*,mach_msg_type_number_t*)>);
static_assert(std::is_same_v<decltype(&task_info), kern_return_t(*)(task_name_t,task_flavor_t,task_info_t,mach_msg_type_number_t*)>);
static_assert(std::is_same_v<decltype(&thread_info), kern_return_t(*)(thread_inspect_t,thread_flavor_t,thread_info_t,mach_msg_type_number_t*)>);
static_assert(std::is_same_v<decltype(&vm_deallocate), kern_return_t(*)(vm_map_t,vm_address_t,vm_size_t)>);
static_assert(std::is_same_v<thread_array_t,thread_act_array_t>);
"""
(root/'public-mach-abi.mm').write_text(fixture+'\n'.join(checks)+'\n')
print('PUBLIC_XNU_ISIM_STRUCT_FIELD_MATCH',len(records['task_vm_info']),len(records['thread_basic_info']),len(checks),flush=True)
