#!/usr/bin/env python3
"""Pinned ZIP, hash and source blob admission primitives."""
import hashlib,pathlib,zipfile
def require(test,msg):
 if not test: raise ValueError(msg)
def blob_sha(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read_zip(path,expected_sha,expected_size):
 require(path.is_file() and not path.is_symlink(),"not a regular pinned ZIP")
 require(path.stat().st_size==expected_size and expected_size<=128_000_000,"ZIP size")
 with path.open("rb") as f:require(hashlib.file_digest(f,"sha256").hexdigest()==expected_sha,"ZIP digest")
 z=zipfile.ZipFile(path)
 infos=z.infolist()
 require(len(infos)==len({i.filename for i in infos}),"duplicate ZIP member")
 require(sum(i.file_size for i in infos)<=500_000_000,"expanded ZIP limit")
 require(all(not i.filename.startswith("/") and ".." not in pathlib.PurePosixPath(i.filename).parts for i in infos),"unsafe ZIP member")
 require(z.testzip() is None,"ZIP CRC")
 return z
