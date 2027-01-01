import json, pathlib, sys, zipfile, hashlib, collections
zip_path,out=map(pathlib.Path,sys.argv[1:])
sha=hashlib.sha256(zip_path.read_bytes()).hexdigest()
assert sha=="bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75",sha
with zipfile.ZipFile(zip_path) as z:
    matches=[n for n in z.namelist() if n.endswith("ordered-link-object-census.json")]
    assert len(matches)==1,matches
    old=json.loads(z.read(matches[0]))
new=json.loads((out/"ordered-link-object-census.json").read_text())
oldmap={x["target"]:x for x in old}
newmap={x["target"]:x for x in new}
assert len(oldmap)==3077
assert len(newmap)==len(new)
common=sorted(oldmap.keys() & newmap.keys())
only_old=sorted(oldmap.keys()-newmap.keys())
only_new=sorted(newmap.keys()-oldmap.keys())
same_input_path=[t for t in common if oldmap[t]["original_inputs"]==newmap[t]["original_inputs"]]
changed_input_path=[t for t in common if oldmap[t]["original_inputs"]!=newmap[t]["original_inputs"]]
result={"baseline_engine":"95122026668d749d712dbdb069255e7385e5029f","current_engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","baseline_artifact_id":18246390530,"baseline_digest":sha,"common_target_labels":len(common),"common_labels_with_identical_graph_input_paths":len(same_input_path),"common_labels_with_different_graph_input_paths":len(changed_input_path),"only_3503":only_old,"only_3479":only_new,"common_labels":common,"same_input_path_labels":same_input_path,"changed_input_path_labels":changed_input_path,"old_swift":[x["target"] for x in old if x["scope"]=="swift-device"],"new_swift":[x["target"] for x in new if x["scope"]=="swift-device"],"binary_reuse_authorized":False,"source_identity_established":False,"command_and_dependency_identity_established":False}
(out/"graph-comparison-3503-vs-3479.json").write_text(json.dumps(result,indent=2)+"\n")
print("EXACT_LINK_LABEL_COMPARISON",json.dumps({k:v for k,v in result.items() if not isinstance(v,list)}),flush=True)
print("UNIQUE_TARGET_LABELS",len(only_old),len(only_new),flush=True)
