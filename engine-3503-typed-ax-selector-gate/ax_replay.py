#!/usr/bin/env python3
"""Run exact pinned v2 strict source with two narrow gates, no mutation of previous branch."""
import hashlib,pathlib,sys,difflib
p=pathlib.Path(__file__).resolve().parent
old=p.parent/"engine-strict-partial-link-3035-swift56-os-frontier"/"strict.py"
raw=old.read_bytes()
assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="635aaa7c91cf91a464a424c5d9709bf53c5d6078"
src=raw.decode()
needle="    batch_variants.append(ax_evidence)\n"
assert src.count(needle)==1
insert=needle+"# Exactly one independently verified selected AX selector correction; both native/mixed profiles use it.\nimport ax_runtime\nax_runtime.apply(globals())\n"
patched=src.replace(needle,insert,1)+"\n# Strict output cannot be retained without actual v2 input/ABI/selector/MTLB comparison.\nax_runtime.audit(globals())\n"
assert patched.replace(insert,needle,1).removesuffix("\n# Strict output cannot be retained without actual v2 input/ABI/selector/MTLB comparison.\nax_runtime.audit(globals())\n")==src
out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
(out/"strict-source-only-insertion.patch").write_text("".join(difflib.unified_diff(src.splitlines(True),patched.splitlines(True),fromfile="ff420422:strict.py",tofile="strict.py+AX gate")))
sys.path[:0]=[str(p),str(old.parent)]
exec(compile(patched,str(old),"exec"),{"__name__":"__main__","__file__":str(old)})
