import sys
root = sys.argv[1]
sys.path.insert(0, root); sys.path.insert(0, root + "/tests/v2_notice")
import notice_cases as nc
from v2_core.display import plain_notice
res = nc.more_results(root)
for name in sys.argv[2:]:
    p = plain_notice(res[name])
    print("=====", name, res[name].run_class)
    print("\n".join([p.heading, *p.body, *p.notes, "────────", *p.detail]))
