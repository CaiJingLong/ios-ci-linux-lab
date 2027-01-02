import pathlib
base=pathlib.Path('engine-dart-public-thread1')
p=base/'public-thread.py';s=p.read_text()
needle='(out/"thread-public-header-manifest.json").write_text'
idx=s.index(needle)
insert=r'''# Repair compatibility header closure using exact original source, not guessed declarations.
public_cdefs=(evidence/"public-cdefs.h").read_text()
assert re.search(r'#ifdef PLATFORM_iPhoneOS\s*/\* Platform: iPhoneOS \*/\s*#define __DARWIN_ONLY_64_BIT_INO_T\s+1',public_cdefs)
assert re.search(r'#\s+if __DARWIN_ONLY_64_BIT_INO_T\s*#\s+define __DARWIN_64_BIT_INO_T 1',public_cdefs)
assert re.search(r'#if __DARWIN_64_BIT_INO_T\s*typedef __darwin_ino64_t __darwin_ino_t;', (evidence/"sys/_types.h").read_text())
assert re.search(r"(?m)^#define __kernel_ptr_semantics[ \t]*$",public_cdefs)
cdefs=usr/"sys/cdefs.h"
before=sha(cdefs);cdefs.write_text(cdefs.read_text()+"""
/* iPhoneOS public XNU product configuration: 64-bit inode ABI. */
#if defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__) && !defined(KERNEL)
#ifndef __DARWIN_64_BIT_INO_T
#define __DARWIN_64_BIT_INO_T 1
#endif
#endif
/* Exact public XNU cdefs.h annotation expands empty in user space. */
#if !defined(KERNEL) && !defined(__kernel_ptr_semantics)
#define __kernel_ptr_semantics
#endif
""")
installed.append({"header":"sys/cdefs.h","policy":"iPhoneOS ABI rule verified from exact public XNU cdefs.h; compatibility only","before_sha256":before,"actual_sha256":sha(cdefs),"public_source_sha256":sha(evidence/"public-cdefs.h")})
pub_mach=(evidence/"public-mach_types.h").read_text()
for n in ("mach/vm_purgable.h","mach/mach_voucher_types.h"):
    directive="#include <"+n+">";assert directive in pub_mach
    dest=usr/n;raw=evidence/n
    before=sha(dest) if dest.exists() else None
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(raw.read_bytes());assert sha(dest)==sha(raw)
    installed.append({"header":n,"policy":"intact exact public XNU dependency","before_sha256":before,"actual_sha256":sha(dest),"public_source_sha256":sha(raw)})
errno_path=usr/"sys/errno.h"
assert not errno_path.exists(),"new observed missing sys/errno.h must actually be absent"
errno_path.write_bytes((evidence/"sys/errno.h").read_bytes())
assert sha(errno_path)==sha(evidence/"sys/errno.h")
installed.append({"header":"sys/errno.h","policy":"intact original XNU public header for actual missing direct include","actual_sha256":sha(errno_path),"public_source_sha256":sha(evidence/"sys/errno.h")})
mach_types=usr/"mach/mach_types.h"
before=sha(mach_types)
m=mach_types.read_text()
for n in ("mach/vm_purgable.h","mach/mach_voucher_types.h"):
    directive="#include <"+n+">"
    if directive not in m:m+="\n"+directive+"\n"
mach_types.write_text(m)
installed.append({"header":"mach/mach_types.h","policy":"replay two missing include edges from exact public XNU mach_types.h; compatibility only","before_sha256":before,"actual_sha256":sha(mach_types),"public_source_sha256":sha(evidence/"public-mach_types.h")})
# thread_self_trap/mach_reply_port appeared behind PRIVATE in the XNU source.
# The actual Dart TU does not use Mach traps; never broaden visibility.
assert re.search(r'(?s)#ifdef\s+PRIVATE.*?thread_self_trap\(void\).*?#endif\s*/\*\s*PRIVATE',old)
'''
s=s[:idx]+insert+s[idx:]
oldproof='''using MachTrap = mach_port_name_t (*)(void);
static_assert(__is_same(decltype(&mach_reply_port),MachTrap));
static_assert(__is_same(decltype(&thread_self_trap),MachTrap));'''
newproof='''#if defined(PRIVATE) || defined(KERNEL)
#error private or kernel API must not be enabled
#endif
static_assert(__DARWIN_64_BIT_INO_T==1);
static_assert(EINVAL==22);
static_assert(sizeof(vm_purgable_t)==4);
static_assert(sizeof(mach_voucher_attr_key_t)==4);
static_assert(sizeof(mach_voucher_attr_value_handle_t)==8);
static_assert(sizeof(mach_voucher_attr_raw_recipe_t)==8);
static_assert(sizeof(mach_voucher_attr_raw_recipe_array_t)==8);'''
assert oldproof in s
s=s.replace(oldproof,newproof)
assert s.count("#include <stddef.h>")==1
s=s.replace("#include <stddef.h>","#include <sys/errno.h>\n#include <sys/sysctl.h>\n#include <stddef.h>")
p.write_text(s)
