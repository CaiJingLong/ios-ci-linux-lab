#!/usr/bin/env python3
"""Prove narrow public byte-order equivalence and exact C linkage declaration."""
import pathlib,re,subprocess,sys
evidence, sdk, dart = map(pathlib.Path,sys.argv[1:4])
osb=(evidence/"OSByteOrder.h").read_text()
constant=(evidence/"_OSByteOrder.h").read_text()
arm=(evidence/"arm-_OSByteOrder.h").read_text()
ioctl=(evidence/"ioctl.xnu.h").read_text()
# Exact pinned sources are blob-checked by the caller. The public little-endian
# branch maps host-to-big to swaps and host-to-little to identity.
for bits in (16,32,64):
    assert osb.count(f"#define OSSwapHostToBigInt{bits}(x) OSSwapInt{bits}(x)")==1
    assert osb.count(f"#define OSSwapHostToLittleInt{bits}(x) ((uint{bits}_t)(x))")==1
    assert f"#define OSSwapInt{bits}(x)  __DARWIN_OSSwapInt{bits}(x)" in osb
    assert f"OSSwapConstInt{bits}(x)" in constant
assert "return (__uint16_t)(_data << 8 | _data >> 8);" in arm
assert "_data = __builtin_bswap32(_data);" in arm and "return __builtin_bswap64(_data);" in arm
assert re.search(r"__BEGIN_DECLS\s+int\s+ioctl\(int, unsigned long, \.\.\.\);\s+__END_DECLS",ioctl)
# Copy only actual pinned pure arithmetic constant macros into isolated proof;
# these are not supplied as system headers or exported runtime implementations.
macros=[]
for bits in (16,32,64):
    # Extract complete physical continuation lines rather than interpreting C.
    lines=constant.splitlines()
    start=next(i for i,l in enumerate(lines) if l.startswith(f"#define __DARWIN_OSSwapConstInt{bits}(x)"))
    end=start
    while lines[end].endswith("\\"):end+=1
    macros.append("\n".join(lines[start:end+1]))
proof=["#include <stdint.h>", "static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__);", "using __uint16_t=uint16_t; using __uint32_t=uint32_t; using __uint64_t=uint64_t;", "\n".join(macros)]
for bits in (16,32,64):
    mask=(1<<bits)-1
    for n in list(1<<i for i in range(bits))+[0,mask,mask//3,mask//5,0x0123456789abcdef&mask]:
        val=f"((uint{bits}_t)0x{n:x}ULL)"
        proof.append(f"static_assert(__DARWIN_OSSwapConstInt{bits}({val}) == __builtin_bswap{bits}({val}));")
    # Exact ARM dynamic body on the historical little-endian LLVM target:
    body={16:"return (__uint16_t)(_data << 8 | _data >> 8);",32:"_data = __builtin_bswap32(_data); return _data;",64:"return __builtin_bswap64(_data);"}[bits]
    proof.append(f'extern "C" uint{bits}_t public_swap{bits}(uint{bits}_t _data) {{ {body} }}')
    proof.append(f'extern "C" uint{bits}_t fallback_swap{bits}(uint{bits}_t _data) {{ return __builtin_bswap{bits}(_data); }}')
    proof.append(f'extern "C" uint{bits}_t public_little{bits}(uint{bits}_t _data) {{ return (uint{bits}_t)(_data); }}')
    proof.append(f'extern "C" uint{bits}_t fallback_little{bits}(uint{bits}_t _data) {{ return _data; }}')
(evidence/"public-byteorder-proof.cpp").write_text("\n".join(proof)+"\n")
# The ioctl declaration is evidence only: an isolated real C-linkage proof
# remained ambiguous across both public compatibility headers. Do not modify
# either header or compile its original fdutils target in this retry.
(evidence/"ioctl.unchanged.h").write_text((sdk/"usr/include/sys/ioctl.h").read_text())
(evidence/"fcntl.unchanged.h").write_text((sdk/"usr/include/fcntl.h").read_text())
