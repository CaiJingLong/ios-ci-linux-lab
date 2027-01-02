#!/usr/bin/env python3
import pathlib,re,sys,json
p=pathlib.Path(sys.argv[1]);s=p.read_text()
def calls(n):
    return [x.strip() for x in s.splitlines() if "call swiftcc" in x and "@"+n+"(" in x]
def split(x):
    return x.split("@",1)[1].split("(",1)[1].split(")",1)[0].split(", ")
def shape(args):
    return [x.split()[0] for x in args]
prepare=calls("lab_translation_prepare_binding_source");host=calls("lab_translation_make_host_source");destroy=calls("lab_translation_destroy_binding")
expected={"prepare":["ptr"]*6,"host":["ptr","i64","ptr","i1","double","double","double","double"],"destroy":["ptr","ptr"]}
actual={"prepare":[shape(split(x)) for x in prepare],"host":[shape(split(x)) for x in host],"destroy":[shape(split(x)) for x in destroy]}
facts={"scope":"Own Linux Swift compiler IR only","actual":actual,"expected":expected,"native_string_decode":any("String" in l and "UTF16" in l for l in s.splitlines()),"actual_calls":{"prepare":prepare,"host":host,"destroy":destroy}}
pathlib.Path(sys.argv[2]).write_text(json.dumps(facts,indent=2)+"\n")
assert all(actual[k] and all(x==expected[k] for x in actual[k]) for k in actual),actual
assert re.search(r"define .*@lab_translation_host_from_utf16\(",s)
print("ACTUAL_OWN_SWIFT_CALL_SHAPES_MATCH_ADAPTER")
