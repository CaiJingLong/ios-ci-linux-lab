#!/usr/bin/env python3
"""Replay original v3 strict link with only three corrected data-object slots."""
import difflib, hashlib, pathlib, sys
p=pathlib.Path(__file__).resolve().parent
ax=p.parent/"engine-3503-typed-ax-selector-gate"
old=p.parent/"engine-strict-partial-link-3035-swift56-os-frontier"/"strict.py"
raw=old.read_bytes()
assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="635aaa7c91cf91a464a424c5d9709bf53c5d6078"
src=raw.decode();needle="    batch_variants.append(ax_evidence)\n"
assert src.count(needle)==1
insert=needle+"# Verified v3 AX and only three framing corrections.\nimport ax_runtime\nax_runtime.apply(globals())\n"
suffix="\n# Retain output only after exact v3 ABI and corrected MTLB parity.\nframe_runtime.audit(globals())\n"
needle2='write(OUT/"batch-variant-inputs.json",'
assert src.count(needle2)==1
insert2="import frame_runtime\nframe_runtime.apply(globals())\n"+needle2
patched=src.replace(needle,insert,1).replace(needle2,insert2,1)+suffix
assert patched.replace(insert,needle,1).replace(insert2,needle2,1).removesuffix(suffix)==src
out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
(out/"strict-source-only-insertion.patch").write_text("".join(difflib.unified_diff(src.splitlines(True),patched.splitlines(True),fromfile="487f48fc:strict.py",tofile="strict.py+AX+framing gate")))
sys.path[:0]=[str(p),str(ax),str(old.parent)]
exec(compile(patched,str(old),"exec"),{"__name__":"__main__","__file__":str(old)})
