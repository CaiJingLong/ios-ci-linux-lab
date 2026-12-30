# Final compatible C++ runtime profile

Use the verified prior 49+19+3 artifacts and exact preprocessing audit.
Only the 13 conservative candidates with added public wctype declarations are
recompiled with the final compatibility header profile. The remaining 55
identical preprocessed units and 3 already final-profile units are reused
byte-for-byte. Verify exact original GN commands, sources, profile patches,
and candidate final preprocessor hashes. Real Mach-O code sections, relocation
records and external symbols are compared between old/new versions.

All 71 generated runtime targets are archived for evidence. GN declares one
libcxx_nolto.new.o alternate which is not active for iPhoneOS; the actual
iOS-selected runtime subset archive contains 70 members, excluding this
unused alternate. Both archives checked for strong duplicate definitions.
The actual old strict renderer force-load diagnostic is reproduced, then
compared to the final archives; no private system dependencies are supplied.
This verifies the final compatible header profile only, not Apple SDK
equivalence, complete framework link, production release, or device runtime.
