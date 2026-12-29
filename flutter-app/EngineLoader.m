#import <Foundation/Foundation.h>
#include <dlfcn.h>
#include <stdio.h>
int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 2) return 2;
        void *handle = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
        if (handle == NULL) {
            fprintf(stderr, "REAL_ENGINE_DLOPEN_FAILED: %s\n", dlerror());
            return 1;
        }
        Class engine = NSClassFromString(@"FlutterEngine");
        if (!engine) {
            fprintf(stderr, "FlutterEngine class not found after loading actual binary\n");
            return 1;
        }
        puts("REAL_FLUTTER_ENGINE_LOADED");
        return 0;
    }
}
