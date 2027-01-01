#!/usr/bin/env python3
"""Negative/round-trip fixtures. Never writes an actual replacement or device artifact."""
import pathlib,sys,struct,zipfile,hashlib
from mtlb_gate import BASE, baseline, audit_baseline, parse_group, rebuild_group, Entry, tags, require
def reject(fn,d):
 try:fn()
 except (ValueError,UnicodeError,struct.error):return
 raise AssertionError("admitted invalid fixture: "+d)
def run(base):
 all_rows=audit_baseline(base)
 checks=0
 for g in BASE:
  rows,m,p=baseline(base,g);original=rebuild_group(rows,{})
  assert hashlib.sha256(original).hexdigest()==m["payload_sha256"];checks+=1
  # Corrupt real AIR byte without updating stored hash.
  x=bytearray(original);bo=struct.unpack_from("<Q",x,72)[0];x[bo+24]^=1
  reject(lambda:parse_group(bytes(x)),"AIR corruption");checks+=1
  # Incorrect file size, offsets, function count.
  for offset,value in [(16,len(original)+1),(24,89),(40,1000000000)]:
   x=bytearray(original);struct.pack_into("<Q",x,offset,value)
   reject(lambda:parse_group(bytes(x)),"header range");checks+=1
  x=bytearray(original);struct.pack_into("<I",x,88,len(rows)+1)
  reject(lambda:parse_group(bytes(x)),"count");checks+=1
  # Unknown replacement or malformed AIR wrapper rejected.
  reject(lambda:rebuild_group(rows,{"__not_original_entry":rows[0].air}),"unknown replacement");checks+=1
  reject(lambda:rebuild_group(rows,{rows[0].name:b"not-air"}),"non-AIR placeholder");checks+=1
  # Duplicated entry names rejected even if tags remain syntactically valid.
  dupe=list(rows);dupe[1]=rows[0]
  reject(lambda:rebuild_group(dupe,{}),"duplicate function");checks+=1
  # Synthetic output only: swap known old valid AIR bytes to exercise actual
  # hash/size/offset recalculation. This is explicitly NOT a semantic candidate.
  rep={rows[0].name:rows[-1].air};rebuilt=rebuild_group(rows,rep);new=parse_group(rebuilt)
  assert new[0].air==rows[-1].air and [e.name for e in new]==[e.name for e in rows] and all(e.pub==o.pub for e,o in zip(new,rows));checks+=1
  assert all(new[i].air==rows[i].air for i in range(1,len(rows)));checks+=1
 print(f"baseline exact 64 + {checks} round-trip / negative / synthetic-rebuild checks; no emitted replacement")
if __name__=="__main__":run(pathlib.Path(sys.argv[1]))
