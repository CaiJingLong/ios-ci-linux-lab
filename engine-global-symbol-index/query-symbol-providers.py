#!/usr/bin/env python3
"""Batch exact raw-symbol query; no compilation or linking.

usage: python3 query-symbol-providers.py symbol-provider-index.sqlite missing.txt
One symbol per line (as printed by ld64.lld); use --all-directions for imports.
"""
import argparse,collections,json,pathlib,sqlite3
p=argparse.ArgumentParser();p.add_argument("database");p.add_argument("symbol_list");p.add_argument("--all-directions",action="store_true");p.add_argument("--active-native-only",action="store_true");a=p.parse_args()
db=sqlite3.connect("file:"+str(pathlib.Path(a.database).resolve())+"?mode=ro",uri=True)
db.row_factory=sqlite3.Row
symbols=list(dict.fromkeys(x.strip() for x in pathlib.Path(a.symbol_list).read_text().splitlines() if x.strip()))
result={s:[] for s in symbols}
allowed={"authoritative-ABI-corrected","canonical-runtime-native","native-mixed-profile-candidate"}
groups=collections.defaultdict(set)
for i in range(0,len(symbols),400):
    batch=symbols[i:i+400]
    sql="SELECT * FROM provider_inventory WHERE symbol IN ("+",".join("?" for _ in batch)+")"
    if not a.all_directions:sql+=" AND direction='defined'"
    for r in db.execute(sql,batch):
        if a.active_native_only and r["disposition"] not in allowed:continue
        groups[(r["symbol"],r["sha256"])].add((r["direction"],r["binding"],r["visibility"],r["raw_type"]))
        row=result[r["symbol"]]
        if not any(x["sha256"]==r["sha256"] for x in row):
            row.append({"sha256":r["sha256"],"kind":r["kind"],"triple":r["triple"],"disposition":r["disposition"]})
cache={}
for s,providers in result.items():
    for r in providers:
        h=r["sha256"]
        r["symbol_table_entries"]=[dict(zip(("direction","binding","visibility","raw_type"),x)) for x in sorted(groups[(s,h)])]
        if h not in cache:
            ts=[dict(x) for x in db.execute("SELECT DISTINCT m.target,COALESCE(t.source,m.source) source,m.method,m.artifact_id FROM mappings m LEFT JOIN targets t ON t.target=m.target WHERE m.sha256=? ORDER BY m.target,m.method",(h,))]
            locs=[dict(x) for x in db.execute("SELECT a.id,a.label,a.zip_sha256,a.role,a.head_sha,a.run_id,o.location,o.occurrence_policy FROM occurrences o JOIN artifacts a ON o.artifact_id=a.id WHERE o.sha256=? ORDER BY a.id,o.location",(h,))]
            cache[h]=(ts,locs)
        r["targets"],r["locations"]=cache[h]
    providers.sort(key=lambda r:(r["disposition"] not in allowed,r["disposition"],r["sha256"]),reverse=False)
print(json.dumps({"symbols_queried":len(symbols),"unique_provider_content_hashes":len(cache),"results":result,"no_active_native_candidates":[s for s,p in result.items() if not any(r["disposition"] in allowed for r in p)],"caveat":"Native mixed-profile candidate is not link-compatible evidence; LTO and historical/experimental alternatives are not native providers. Exact raw symbol names only."},indent=2))
