#include <stddef.h>
#include <stdint.h>
#include <sys/statvfs.h>
#include <sys/stat.h>
#include <dirent.h>
#include <copyfile.h>
_Static_assert(sizeof(fsblkcnt_t)==4 && sizeof(fsfilcnt_t)==4,"Darwin public statvfs count types");
_Static_assert(sizeof(struct statvfs)==64 && _Alignof(struct statvfs)==8,"Darwin LP64 statvfs layout");
_Static_assert(offsetof(struct statvfs,f_blocks)==16 && offsetof(struct statvfs,f_favail)==36 && offsetof(struct statvfs,f_fsid)==40 && offsetof(struct statvfs,f_namemax)==56,"Darwin field offsets");
_Static_assert(sizeof(struct stat)==144 && offsetof(struct stat,st_ino)==8 && offsetof(struct stat,st_atimespec)==32 && offsetof(struct stat,st_size)==96 && offsetof(struct stat,st_qspare)==128,"Darwin XNU stat64 existing compatibility layout");
_Static_assert(offsetof(struct dirent,d_ino)==0 && offsetof(struct dirent,d_seekoff)==8 && offsetof(struct dirent,d_reclen)==16 && offsetof(struct dirent,d_type)==20 && offsetof(struct dirent,d_name)==21,"Darwin XNU dirent64 existing fields");
_Static_assert(sizeof(copyfile_state_t)==8 && sizeof(copyfile_flags_t)==4 && COPYFILE_DATA==8,"Darwin copyfile ABI");
int probe(const char *p,struct statvfs *s) { return statvfs(p,s); }
