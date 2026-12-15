import sys, json, os
root = sys.argv[1]; out = sys.argv[2]
sys.path.insert(0, root)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notice_cases_copy as nc
f = nc.facts(root)
json.dump(f, open(out, "w"), ensure_ascii=False, indent=1, sort_keys=True)
print("ok", len(json.dumps(f)))
