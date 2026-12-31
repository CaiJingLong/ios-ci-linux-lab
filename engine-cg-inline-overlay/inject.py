import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
anchor='  result=subprocess.run(cmd,cwd=build,text=True,capture_output=True,timeout=180)'
assert s.count(anchor)==1
s=s.replace(anchor,'''  import os,sys
  sys.path.insert(0,os.environ["CG_CORRECTION_SCRIPT"])
  import cg_hook
  cg_hook.before(cmd,build,tools,work,t)
'''+anchor)
p.write_text(s)
