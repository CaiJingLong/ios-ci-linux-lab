import difflib,hashlib,json,pathlib,subprocess,sys
sdk,out=map(pathlib.Path,sys.argv[1:3]); include=sdk/"usr/include"
refs=json.loads((pathlib.Path(__file__).parent/"provenance.json").read_text())
(out/"public-filesystem-provenance.json").write_text(json.dumps(refs,indent=2)+"\n")
for r in refs:
    data=subprocess.check_output(["curl","-fLsS","--retry","2","--max-time","60",f"https://raw.githubusercontent.com/{r['repo']}/{r['ref']}/{r['path']}"])
    assert hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()==r["sha"]
    if r["path"]=="bsd/sys/_types.h":
        assert b"unsigned int    __darwin_fsblkcnt_t" in data and b"unsigned int    __darwin_fsfilcnt_t" in data
    if r["path"]=="copyfile.h":
        assert b"COPYFILE_DATA\t    (1<<3)" in data
new_headers={
"sys/statvfs.h":r'''#pragma once
/* Public Darwin Libc statvfs ABI declarations only, from pinned OSS Libc/XNU. */
#include <sys/types.h>
#include <stdint.h>
#include <_isim_cdefs.h>
typedef unsigned int fsblkcnt_t;
typedef unsigned int fsfilcnt_t;
struct statvfs {
    unsigned long f_bsize;
    unsigned long f_frsize;
    fsblkcnt_t f_blocks, f_bfree, f_bavail;
    fsfilcnt_t f_files, f_ffree, f_favail;
    unsigned long f_fsid, f_flag, f_namemax;
};
#define ST_RDONLY 0x00000001
#define ST_NOSUID 0x00000002
__BEGIN_DECLS
int fstatvfs(int, struct statvfs *);
int statvfs(const char *, struct statvfs *);
__END_DECLS
''',
"copyfile.h":r'''#pragma once
/* Public Darwin copyfile ABI declarations only, from pinned OSS copyfile. */
#include <stdint.h>
#include <_isim_cdefs.h>
typedef struct _copyfile_state *copyfile_state_t;
typedef uint32_t copyfile_flags_t;
#define COPYFILE_DATA (1<<3)
__BEGIN_DECLS
int fcopyfile(int, int, copyfile_state_t, copyfile_flags_t);
int copyfile_state_free(copyfile_state_t);
copyfile_state_t copyfile_state_alloc(void);
__END_DECLS
'''
}
diff=[]
for name,body in new_headers.items():
    p=include/name
    assert not p.exists(),p
    p.write_text(body)
    diff.extend(difflib.unified_diff([],body.splitlines(True),fromfile="/dev/null",tofile=name))
p=include/"sys/stat.h";old=p.read_text()
addition=r'''
/* Public Darwin stat.h declarations and mode/time constants. No definitions. */
#ifndef S_ISBLK
#define S_ISBLK(m) (((m)&S_IFMT)==S_IFBLK)
#endif
#ifndef S_ISCHR
#define S_ISCHR(m) (((m)&S_IFMT)==S_IFCHR)
#endif
#ifndef S_ISFIFO
#define S_ISFIFO(m) (((m)&S_IFMT)==S_IFIFO)
#endif
#ifndef S_ISSOCK
#define S_ISSOCK(m) (((m)&S_IFMT)==S_IFSOCK)
#endif
#ifndef UTIME_NOW
#define UTIME_NOW -1
#define UTIME_OMIT -2
#endif
__BEGIN_DECLS
int fchmod(int, mode_t);
int fchmodat(int, const char *, mode_t, int);
int lchmod(const char *, mode_t);
int futimens(int, const struct timespec[2]);
int utimensat(int, const char *, const struct timespec[2], int);
__END_DECLS
'''
p.write_text(old+addition)
diff.extend(difflib.unified_diff(old.splitlines(True),(old+addition).splitlines(True),fromfile="sys/stat.h before",tofile="sys/stat.h after"))
# The existing compatibility fcntl header declares POSIX APIs with C++
# linkage; the public XNU fcntl.h wraps these in __BEGIN_DECLS. Correct only
# the three publicly evidenced declarations, preserving inline bodies.
p=include/"fcntl.h";old=p.read_text();new=old
for proto in ["int open(const char *, int, ...);","int openat(int, const char *, int, ...);","int fcntl(int, int, ...);"]:
    assert new.count(proto)==1,proto
    new=new.replace(proto,'#ifdef __cplusplus\nextern "C" {\n#endif\n'+proto+"\n#ifdef __cplusplus\n}\n#endif")
p.write_text(new)
diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="fcntl.h before",tofile="fcntl.h after"))
(out/"public-filesystem-declarations.patch").write_text("".join(diff))
print("PUBLIC_FILESYSTEM_DECLARATIONS_ONLY",flush=True)
