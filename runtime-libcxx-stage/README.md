# Flutter libc++ __fl source_set prototype

Only genuine libcxx and libcxxabi target source commands from Flutter's
pinned GN graph are run. No prior Dart/FML/Renderer/Swift/compiler-rt source
is rebuilt. Exact DEPS revisions, GN target descriptions, public compatibility
header patches, commands, compiler diagnostics and verified device object
hashes are preserved. No host STL, fake system implementation, or proprietary
SDK bytes are used.

The source compile phase reports each successful and blocked target separately,
including any device header gaps. The native archive is a verified **subset**;
it is not a whole libc++ or SDK. The previous Renderer strict diagnostic
archive is reused unchanged to measure exact linker symbol delta. The strict
link is allowed to fail because this is not a full closure; actual status and
all symbols are reported. No physical device or whole Flutter claim.
