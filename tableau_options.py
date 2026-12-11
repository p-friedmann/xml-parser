"""Extract every workbook option family that the core parser does not cover.

extract_options(root) -> {category: [record, ...]}

Each record is a flat dict. Records that belong to a worksheet or dashboard carry
that name in 'worksheet' or 'dashboard'. Categories are the unit the team decides on
(keep or drop), see report_to_powerbi.py.
"""
from pathlib import Path


def _attrs(e, *skip):
    """Attributes without namespaced (ns0:...) or xmlns entries."""
    return {k: v for k, v in e.attrib.items()
            if not k.startswith("{") and not k.startswith("xmlns") and k not in skip}


def _text(e):
    return "".join(r.text or "" for r in e.iter("run")).strip()


def _first_function(e):
    gf = e.find(".//groupfilter")
    return gf.get("function") if gf is not None else ""


def _unique(xs):
    return list(dict.fromkeys(x for x in xs if x))


def source_schema(root):
    out = []
    for rel in root.iter("relation"):
        if rel.get("type") == "table" and rel.get("table"):
            for col in rel.iter("column"):
                out.append({"table": rel.get("table"), "column": col.get("name"),
                            "datatype": col.get("datatype"), "ordinal": col.get("ordinal")})
    return out


def joins(root):
    out = []
    for rel in root.iter("relation"):
        if rel.get("type") == "join":
            out.append({"join": rel.get("join"),
                        "keys": "; ".join(_unique(e.get("op") for e in rel.iter("expression")))})
    return out


def extracts(root):
    out = []
    for ex in root.iter("extract"):
        conn = ex.find("connection")
        out.append({"enabled": ex.get("enabled"),
                    "type": conn.get("class") if conn is not None else "",
                    "file": Path(conn.get("dbname", "")).name if conn is not None else ""})
    return out


def groups_sets_bins(root):
    out = []
    for g in root.iter("group"):
        out.append({"kind": "group", "name": g.get("name"), "function": _first_function(g)})
    for c in root.iter("column-instance"):
        out.append({"kind": "column_instance", "name": c.get("name"),
                    "source": c.get("column"), "derivation": c.get("derivation")})
    for b in root.iter("bin"):
        out.append({"kind": "bin", "name": b.get("name"), "size": b.get("size")})
    for s in root.iter("set"):
        out.append({"kind": "set", "name": s.get("name")})
    return out


def aliases(root):
    out = []
    for ds in root.findall("datasources/datasource"):
        for col in ds.findall("column"):
            for al in col.iter("alias"):
                out.append({"datasource": ds.get("name"), "field": col.get("name"),
                            "key": al.get("key"), "value": al.get("value")})
    return out


def field_formats(root):
    out = []
    for ds in root.findall("datasources/datasource"):
        for col in ds.findall("column"):
            if col.get("hidden") == "true" or col.get("default-format"):
                out.append({"field": col.get("name"), "hidden": col.get("hidden"),
                            "default_format": col.get("default-format")})
    return out


def worksheet_items(root):
    """Sorts, reference lines, axes, encodings, filters and titles, grouped by category."""
    cats = {"sorts": [], "reference_lines": [], "axes": [], "encodings": [], "filters": [], "titles": []}
    for ws in root.findall("worksheets/worksheet"):
        name = ws.get("name")
        for s in ws.iter("sort"):
            cats["sorts"].append({"worksheet": name, **_attrs(s)})
        for r in ws.iter("reference-line"):
            cats["reference_lines"].append({"worksheet": name, **_attrs(r)})
        for a in ws.iter("axis"):
            cats["axes"].append({"worksheet": name, **_attrs(a)})
        for enc in ws.iter("encodings"):
            for ch in enc:
                cats["encodings"].append({"worksheet": name, "channel": ch.tag, "column": ch.get("column")})
        for f in ws.iter("filter"):
            members = len(f.findall(".//groupfilter[@function='member']"))
            cats["filters"].append({"worksheet": name, "column": f.get("column"), "class": f.get("class"),
                                    "function": _first_function(f), "members": members})
        title = ws.find("layout-options/title")
        if title is not None and _text(title):
            run = title.find(".//run")
            cats["titles"].append({"worksheet": name, "text": _text(title),
                                   "font": run.get("fontname") if run is not None else "",
                                   "size": run.get("fontsize") if run is not None else ""})
    return cats


def dashboard_items(root):
    zones, devices = [], []
    for db in root.findall("dashboards/dashboard"):
        name = db.get("name")
        for z in db.iter("zone"):
            zones.append({"dashboard": name, "zone_id": z.get("id"), "type": z.get("type-v2") or z.get("type"),
                          "param": z.get("param"), "name": z.get("name"), "x": z.get("x"), "y": z.get("y"),
                          "w": z.get("w"), "h": z.get("h"), "text": _text(z) if z.find(".//run") is not None else ""})
        for dl in db.iter("devicelayout"):
            size = dl.find("size")
            devices.append({"dashboard": name, "device": dl.get("name"),
                            "size": _attrs(size) if size is not None else {}})
    return {"zones": zones, "device_layouts": devices}


def actions(root):
    out = []
    for a in root.iter("action"):
        act = a.find("activation")
        src = a.find("source")
        cmd = a.find("command")
        out.append({"name": a.get("caption") or a.get("name"),
                    "activation": act.get("type") if act is not None else "",
                    "source_type": src.get("type") if src is not None else "",
                    "source_worksheet": src.get("worksheet") if src is not None else "",
                    "command": cmd.get("command") if cmd is not None else "",
                    "params": {p.get("name"): p.get("value") for p in a.iter("param")}})
    return out


def styles_and_colors(root):
    styles, colors = [], []
    for rule in root.iter("style-rule"):
        for f in rule.findall("format"):
            styles.append({"element": rule.get("element"), "attr": f.get("attr"),
                           "value": f.get("value"), "field": f.get("field", "")})
    for p in root.iter("color-palette"):
        colors.append({"kind": "palette", "name": p.get("name"), "colors": "; ".join(c.text or "" for c in p)})
    for enc in root.iter("encoding"):
        if enc.get("palette"):
            colors.append({"kind": "palette_ref", "name": enc.get("palette"), "field": enc.get("field"),
                           "type": enc.get("type")})
    for mp in root.iter("map"):
        if mp.get("to"):
            colors.append({"kind": "color_stop", "name": mp.get("to"), "field": "", "type": ""})
    return styles, colors


def fonts(root):
    out = []
    for run in root.iter("run"):
        if run.get("fontname") or run.get("fontsize"):
            out.append({"text": (run.text or "")[:80], "font": run.get("fontname"),
                        "size": run.get("fontsize"), "bold": run.get("bold")})
    return out


def windows_and_stories(root):
    windows, stories = [], []
    for w in root.iter("window"):
        windows.append({"name": w.get("name"), "class": w.get("class"),
                        "viewpoints": "; ".join(vp.get("name") or "" for vp in w.iter("viewpoint"))})
    for s in root.iter("story"):
        points = [sp.get("caption") or "" for sp in s.iter("story-point")]
        stories.append({"name": s.get("name"), "points": "; ".join(points)})
    return windows, stories


def extract_options(root):
    ws = worksheet_items(root)
    dash = dashboard_items(root)
    styles, colors = styles_and_colors(root)
    windows, stories = windows_and_stories(root)
    groups = groups_sets_bins(root)
    return {
        "source_schema": source_schema(root),
        "joins": joins(root),
        "extracts": extracts(root),
        "groups_sets_bins": groups,
        "aliases": aliases(root),
        "field_formats": field_formats(root),
        "worksheet_sorts": ws["sorts"],
        "reference_lines": ws["reference_lines"],
        "axes": ws["axes"],
        "encodings": ws["encodings"],
        "worksheet_filters": ws["filters"],
        "titles": ws["titles"],
        "dashboard_zones": dash["zones"],
        "device_layouts": dash["device_layouts"],
        "actions_detail": actions(root),
        "styles": styles,
        "colors_palettes": colors,
        "fonts": fonts(root),
        "windows_viewpoints": windows,
        "stories": stories,
    }
