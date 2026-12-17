#!/usr/bin/env python3
"""Static check: every field named in api.py _list()/get_all() field lists exists on that DocType."""
import ast, json, glob, os, re, sys
root = os.path.join(os.path.dirname(__file__), "..", "institute_erp")
meta = {}
for p in glob.glob(root + "/institute_erp/doctype/*/*.json"):
    d = json.load(open(p))
    if d.get("doctype") == "DocType":
        meta[d["name"]] = {f["fieldname"] for f in d.get("fields", [])}
STD = {"name", "creation", "modified", "owner", "docstatus", "idx", "parent", "parenttype"}
src = open(root + "/api.py").read()
tree = ast.parse(src)
bad = []
for n in ast.walk(tree):
    if isinstance(n, ast.Call):
        fn = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
        if fn in ("_list", "get_all", "get_list") and n.args and isinstance(n.args[0], ast.Constant):
            dt = n.args[0].value
            lst = None
            if len(n.args) > 1 and isinstance(n.args[1], ast.List):
                lst = n.args[1]
            for kw in n.keywords:
                if kw.arg == "fields" and isinstance(kw.value, ast.List):
                    lst = kw.value
            if dt in meta and lst:
                for e in lst.elts:
                    if isinstance(e, ast.Constant):
                        f = re.split(r"[ (]", e.value)[0] if "(" not in e.value else None
                        if f and f not in meta[dt] and f not in STD:
                            bad.append((n.lineno, dt, f))
        # frappe.get_doc({"doctype": X, **d}) key checks skipped
for b in bad: print("MISSING", b)
print("checked", len(meta), "doctypes;", len(bad), "missing")
sys.exit(1 if bad else 0)
