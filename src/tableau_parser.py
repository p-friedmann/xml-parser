"""Parse a Tableau workbook (.twb, XML) into the JSON schema used by to_powerbi.py.

Usage:
    python tableau_parser.py <input.twb> <output.json>

A workbook that lost its closing </workbook> tag is closed in memory and flagged.
"""
import json
import re
import sys
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

from tableau_options import extract_options

REF_RE = re.compile(r"\[([^\[\]]*)\]")
PREFIX_RE = re.compile(r"^[a-z]+:(.+):[a-z]{2}$")  # e.g. "none:Startzeit:ok"


def dedupe(xs):
    return list(dict.fromkeys(x for x in xs if x))


def short(name):
    """'[federated.x].[none:Sales:nk]' -> 'Sales'; '[Sales]' -> 'Sales'."""
    if not name:
        return ""
    name = name.rsplit("].[", 1)[-1].strip("[]")
    m = PREFIX_RE.match(name)
    return m.group(1) if m else name


def shelf_refs(text):
    return dedupe(short(x) for x in re.findall(r"\[[^\]]*\]\.\[[^\]]*\]|\[[^\]]*\]", text or ""))


def connection_info(conn):
    info = {"class": conn.get("class", ""), "server": "", "database": "", "file": ""}
    for e in conn.iter():
        if e.get("filename") and not info["file"]:
            info["file"] = Path(e.get("filename")).name
        if e.get("server") and not info["server"]:
            info["server"] = e.get("server")
        if e.get("dbname") and not info["database"]:
            info["database"] = e.get("dbname")
    return info


def parse_datasources(root):
    """Return (sources, fields, calculated fields, parameters)."""
    sources, fields, calcs, params = [], [], [], []
    for d in root.findall("datasources/datasource"):
        dname = d.get("name") or d.get("formatted-name") or "datasource"
        if dname == "Parameters":
            for col in d.findall("column"):
                members = [m.get("alias") or m.get("value") for m in col.iter("member")]
                params.append({
                    "name": short(col.get("name")),
                    "datatype": col.get("datatype"),
                    "default": col.get("value"),
                    "allowed": {"type": "list", "members": members} if members else {"type": "any"},
                    "used_by_worksheets": [],
                })
            continue

        conn = d.find("connection")
        sources.append({
            "id": dname,
            "name": d.get("caption") or dname,
            "connection": connection_info(conn) if conn is not None else {},
            "tables": dedupe(r.get("table") for r in conn.iter("relation")) if conn is not None else [],
            "used_by_worksheets": [],
        })

        for col in d.findall("column"):
            internal = short(col.get("name"))
            caption = col.get("caption") or col.get("alias") or internal
            calc = col.find("calculation")
            if calc is not None and calc.get("formula"):
                formula = calc.get("formula")
                calcs.append({
                    "name": internal, "caption": caption, "datasource": dname,
                    "formula": formula, "datatype": col.get("datatype"),
                    "depends_on_fields": dedupe(REF_RE.findall(formula)),
                    "used_by_worksheets": [],
                })
            else:
                fields.append({
                    "name": internal, "caption": caption, "datasource": dname,
                    "datatype": col.get("datatype"), "role": col.get("role"),
                    "type": col.get("type"), "aggregation": col.get("aggregation"),
                    "used_by_worksheets": [],
                })
    return sources, fields, calcs, params


def parse_worksheets(root):
    out = []
    for ws in root.findall("worksheets/worksheet"):
        t = ws.find("table")
        if t is None:
            t = ws
        mark = t.find(".//mark")
        color = t.find(".//encodings/color")
        out.append({
            "name": ws.get("name"),
            "mark_type": mark.get("class", "") if mark is not None else "",
            "rows": shelf_refs(t.findtext("rows")),
            "columns": shelf_refs(t.findtext("cols")),
            "color": short(color.get("column")) if color is not None and color.get("column") else None,
            "filters": [{"field": short(f.get("column")), "type": f.get("class", ""), "scope": "sheet"}
                        for f in t.iter("filter") if f.get("column")],
            "datasources": dedupe(dsr.get("name") for dsr in t.iter("datasource")),
            "dashboards": [],
        })
    return out


def parse_dashboards(root):
    dashboards = []
    for db in root.findall("dashboards/dashboard"):
        size = db.find("size")
        zones = [{
            "type": z.get("type-v2") or z.get("type") or "",
            "ref": z.get("name") or "",
            "x": z.get("x"), "y": z.get("y"), "w": z.get("w"), "h": z.get("h"),
        } for z in db.iter("zone") if z.get("name") or z.get("type-v2")]
        dashboards.append({
            "name": db.get("name"),
            "size": {"width": size.get("maxwidth"), "height": size.get("maxheight")} if size is not None else {},
            "zones": zones,
            "worksheets": [],
        })
    actions = []
    for a in root.findall("actions/action"):
        first = a[0] if len(a) else None
        actions.append({
            "name": a.get("caption") or a.get("name"),
            "type": first.tag if first is not None else "",
            "source": first.get("source", "") if first is not None else "",
        })
    return dashboards, actions


def read_workbook_text(path):
    """Return the XML text. .twbx/.tdsx are zip archives that contain a .twb/.tds."""
    path = Path(path)
    if path.suffix.lower() in (".twbx", ".tdsx"):
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.lower().endswith((".twb", ".tds")))
            return z.read(name).decode("utf-8", errors="replace")
    return path.read_text(encoding="utf-8", errors="replace")


def load(path):
    raw = read_workbook_text(path).rstrip()
    # only workbooks are closed here; a .tds has its own root element
    truncated = bool(re.search(r"<workbook[\s>]", raw)) and not raw.endswith("</workbook>")
    if truncated:
        raw += "\n</workbook>"
    root = ET.fromstring(raw.encode("utf-8"))
    if root.tag == "datasource":  # .tds file: wrap it so the same code path applies
        wrapper = ET.Element("workbook", {"version": root.get("version", "")})
        ET.SubElement(wrapper, "datasources").append(root)
        root = wrapper
    return root, truncated


def parse_workbook(path):
    """Parse one .twb or .twbx file and return the structured result as a dict."""
    src = Path(path)
    root, truncated = load(src)

    sources, fields, calcs, params = parse_datasources(root)
    worksheets = parse_worksheets(root)
    dashboards, actions = parse_dashboards(root)

    # Dashboard <-> worksheet links
    ws_names = {w["name"] for w in worksheets}
    for db in dashboards:
        db["worksheets"] = dedupe(z["ref"] for z in db["zones"] if z["ref"] in ws_names)
    for w in worksheets:
        w["dashboards"] = [db["name"] for db in dashboards if w["name"] in db["worksheets"]]

    # Field usage by worksheets
    by_name = {}
    for obj in fields + calcs + params:
        by_name.setdefault(obj["name"], obj)
    for w in worksheets:
        refs = dedupe(w["rows"] + w["columns"] + [w["color"]] + [f["field"] for f in w["filters"]])
        for r in refs:
            if r in by_name:
                by_name[r]["used_by_worksheets"].append(w["name"])
        for s in sources:
            if s["id"] in w["datasources"]:
                s["used_by_worksheets"].append(w["name"])
    for obj in fields + calcs + params + sources:
        obj["used_by_worksheets"] = dedupe(obj["used_by_worksheets"])

    # Lineage: source -> worksheet, field -> calculation, field -> worksheet
    lineage = {}
    def link(a, b, kind):
        lineage[(a, b, kind)] = {"from": a, "to": b, "to_type": kind}
    for s in sources:
        for w_name in s["used_by_worksheets"]:
            link(s["name"], w_name, "worksheet")
    for c in calcs:
        for dep in c["depends_on_fields"]:
            link(dep, c["name"], "calculated_field")
    for w in worksheets:
        for r in dedupe(w["rows"] + w["columns"]):
            if r in by_name:
                link(r, w["name"], "worksheet")

    # Quality flags
    flags = []
    if truncated:
        flags.append({"severity": "warning", "code": "truncated_export", "object": src.name,
                      "message": "No closing </workbook> tag; closed in memory for parsing."})
    for w in worksheets:
        if not w["dashboards"]:
            flags.append({"severity": "warning", "code": "unused_worksheet", "object": w["name"],
                          "message": "Worksheet is not placed on any dashboard."})
    unused = [c["caption"] for c in calcs if not c["used_by_worksheets"]]
    if unused:
        flags.append({"severity": "info", "code": "unused_calculations", "object": f"{len(unused)} calculations",
                      "message": "; ".join(unused[:20]) + (" ..." if len(unused) > 20 else "")})

    counts = {"data_sources": len(sources), "fields": len(fields), "calculated_fields": len(calcs),
              "parameters": len(params), "worksheets": len(worksheets),
              "dashboards": len(dashboards), "actions": len(actions)}
    summary = (f"Tableau workbook '{src.stem}' with {counts['data_sources']} data source(s), "
               f"{counts['worksheets']} worksheet(s), {counts['dashboards']} dashboard(s), "
               f"{counts['parameters']} parameter(s) and {counts['calculated_fields']} calculated field(s). "
               "Dashboards: " + ", ".join(f"{db['name']} ({len(db['worksheets'])} sheets)" for db in dashboards) + ".")

    result = {
        "source_file": src.name,
        "source_type": "tableau_workbook",
        "parser_version": "0.3",
        "report": {"name": src.stem, "tableau_version": root.get("version"),
                   "source_build": root.get("source-build"), "truncated_export": truncated, "counts": counts},
        "datasources": sources,
        "fields": fields,
        "calculated_fields": calcs,
        "parameters": params,
        "worksheets": worksheets,
        "dashboards": dashboards,
        "actions": actions,
        "lineage": list(lineage.values()),
        "quality_flags": flags,
        "context_summary": summary,
        "options": extract_options(root),
    }
    return result


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    result = parse_workbook(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{result['report']['counts']} | flags: {len(result['quality_flags'])}")


if __name__ == "__main__":
    main()
