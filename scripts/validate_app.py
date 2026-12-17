#!/usr/bin/env python3
"""Static structural validation of the app (no Frappe needed). Fails on anything bench migrate would likely reject."""
import ast, glob, json, os, re, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "institute_erp")
M = os.path.join(R, "institute_erp")
bad = []
dts = {}
for p in sorted(glob.glob(M + "/doctype/*/*.json")):
    d = json.load(open(p)); dts[d["name"]] = (p, d)
FT = {"Data","Select","Link","Date","Datetime","Time","Int","Float","Currency","Percent","Check","Text","Small Text","Long Text","Text Editor","Table","Attach","Attach Image","Section Break","Column Break","Dynamic Link","Code","JSON","Password","Read Only","HTML","Phone","Duration"}
standard_dt = {"Currency","Company","User","Employee","Account","Customer Group","Payment Entry"}
for name, (p, d) in dts.items():
    base = os.path.basename(p)[:-5]
    folder = os.path.basename(os.path.dirname(p))
    if base != folder: bad.append(f"{name}: json/folder mismatch")
    if folder != re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"): bad.append(f"{name}: folder name should be snake_case of DocType name")
    if not os.path.exists(os.path.join(os.path.dirname(p), "__init__.py")): bad.append(f"{name}: no __init__.py")
    py = os.path.join(os.path.dirname(p), folder + ".py")
    if not os.path.exists(py): bad.append(f"{name}: no controller")
    else:
        t = ast.parse(open(py).read()); cls = name.replace(" ", "")
        if not any(isinstance(n, ast.ClassDef) and n.name == cls for n in t.body): bad.append(f"{name}: controller class {cls} missing")
    names = [f["fieldname"] for f in d.get("fields", [])]
    if len(names) != len(set(names)): bad.append(f"{name}: duplicate fieldnames")
    if d.get("field_order") and set(d["field_order"]) != set(names): bad.append(f"{name}: field_order != fields")
    for f in d.get("fields", []):
        if f["fieldtype"] not in FT: bad.append(f"{name}.{f['fieldname']}: unknown fieldtype {f['fieldtype']}")
        if f["fieldtype"] in ("Link", "Table") and f.get("options"):
            o = f["options"]
            if o not in dts and o not in standard_dt: bad.append(f"{name}.{f['fieldname']}: link target {o} unknown")
            if f["fieldtype"] == "Table" and o in dts and not dts[o][1].get("istable"): bad.append(f"{name}.{f['fieldname']}: {o} is not a child table")
        if f["fieldtype"] == "Select" and not f.get("options"): bad.append(f"{name}.{f['fieldname']}: select w/o options")
        if f.get("fetch_from"):
            lnk = f["fetch_from"].split(".")[0]
            if lnk not in names: bad.append(f"{name}.{f['fieldname']}: fetch_from link {lnk} not a field")
    if d.get("istable") and d.get("permissions"): bad.append(f"{name}: child table should not carry permissions")
    if not d.get("istable") and not d.get("issingle") and not d.get("permissions"): bad.append(f"{name}: no permissions")
    if d.get("is_submittable") and "amended_from" not in names: bad.append(f"{name}: submittable without amended_from")
for p in glob.glob(M + "/report/*/*.json") + glob.glob(M + "/print_format/*/*.json") + glob.glob(M + "/workspace/*/*.json"):
    json.load(open(p))
for p in glob.glob(R + "/**/*.py", recursive=True):
    ast.parse(open(p).read())
# hooks reference real callables
hooks = open(R + "/hooks.py").read()
for dotted in re.findall(r'"(institute_erp\.[a-z_\.]+)"', hooks):
    mod, _, fn = dotted.rpartition(".")
    path = os.path.join(R, "..", *mod.split(".")) + ".py"
    if not os.path.exists(path): bad.append(f"hooks: module {mod} missing"); continue
    if not re.search(r"^def %s\(" % fn, open(path).read(), flags=re.M): bad.append(f"hooks: {dotted} not defined")
# whitelisted api referenced by the adapter exists
api = open(R + "/api.py").read()
adapter = open(R + "/public/js/adapter.js").read()
for fn in set(re.findall(r"api\('(\w+)'", adapter)):
    if not re.search(r"@frappe\.whitelist\([^\n]*\)\s*\n(?:@[^\n]+\n)*def %s\(" % fn, api): bad.append(f"adapter calls api.{fn} which is not whitelisted")
for b in bad: print("INVALID:", b)
print(f"validated {len(dts)} DocTypes: {'FAIL' if bad else 'ok'} ({len(bad)} problems)")
sys.exit(1 if bad else 0)
