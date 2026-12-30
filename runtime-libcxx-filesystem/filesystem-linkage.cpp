#include <fcntl.h>
int linkage_probe(const char *p) { return open(p,O_RDONLY)+openat(AT_FDCWD,p,O_RDONLY)+fcntl(0,F_GETFD); }
