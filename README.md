# Tableau XML Parser: developer handover

Parses the XML of a Tableau workbook or data source into one structured JSON document.
The JSON is the product. Everything else (Power BI tables, DAX drafts, insight reports) is built from it and lives in a separate project.

## Scope

| In scope | Out of scope |
|---|---|
| Reading `.twb`, `.twbx`, `.tds`, `.tdsx` | Connecting to Tableau Server or Cloud |
| Producing one JSON document per file | Reading row data or extract contents |
| Covering the workbook's definition: sources, fields, calculations, sheets, dashboards, actions, styling, layout | Usage statistics, owners, permissions |
| Flagging problems (truncated files, unused objects) | Converting to Power BI or DAX (see the separate project) |

## Contents

| Path | What it is |
|---|---|
| `src/tableau_parser.py` | Core parser. `parse_workbook(path)` returns the JSON as a dict |
| `src/tableau_options.py` | `extract_options(root)`: the 20 option categories |
| `sample/superstore_parsed.json` | Real output for the Superstore demo workbook |
| `tests/test_parser.py` | 14 unit tests with synthetic XML; no external files needed |
| `docs/json_schema.md` | Every top-level key and record shape |
| `docs/extraction_coverage.md` | Full list of what is and is not extracted |
| `docs/developer_guide.md` | Architecture, conventions, how to extend |

## Quick start

```powershell
# parse one file to JSON
python src\tableau_parser.py "C:\path\to\Report.twb" report.json

# run the tests
python -m unittest discover -s tests -v
```

From Python:

```python
import sys
sys.path.insert(0, "src")
from tableau_parser import parse_workbook

result = parse_workbook("Report.twbx")   # .twb, .twbx, .tds, .tdsx
print(result["report"]["counts"])
```

Requires Python 3.9 or newer. Standard library only.

## What can be extracted

Grouped by topic. Full detail in `docs/extraction_coverage.md`.

- **Report metadata:** Tableau version, build, file name, truncation status.
- **Data sources:** name, connection class, server, database, file name, tables and relations, source table columns, joins, extract file.
- **Fields:** name, caption, datatype, role, type, aggregation, hidden flag, default format, aliases.
- **Calculations:** formula, datatype, field dependencies, the worksheets that use them.
- **Parameters:** default value and allowed values.
- **Worksheets:** mark type, row and column shelves, color encoding, filters, titles, sorts, axes, reference lines, all other encodings.
- **Dashboards:** size, zones (type, position, size, text), device layouts, sheets on each dashboard.
- **Interactivity:** actions with activation, source sheet and command parameters.
- **Styling:** style rules, color palettes, color stops, fonts and text runs.
- **Structure:** groups, sets, bins, derived column instances, windows and viewpoints, stories.
- **Relationships:** lineage between sources, fields, calculations and worksheets.
- **Quality flags:** truncated file, worksheets not on any dashboard, calculations not used on sheets.

## What cannot be extracted

- **Row data and extract contents.** Only the file name of an extract is recorded.
- **Usage, owners and permissions.** These are server-side. Use the Tableau REST or Metadata API.
- **Connection secrets and live connection details.** Local file paths and server names are recorded only as written in the file; they may be stale.
- **Visual rendering.** Positions and sizes are recorded, but the parser does not render anything.
- **Intent.** The parser cannot say what a calculation is for or which chart is the business-critical one.

## Known gaps

- Joins, sorts, reference lines, axes and stories are implemented and tested with synthetic XML, but not yet verified against a real workbook that uses them.
- Layout nesting (horizontal and vertical containers) is recorded as zone types and the `param` attribute, but no tree is built.
- Style rules are recorded as flat lists. The parser does not link a palette to the chart that uses it.
- Only Tableau XML formats are supported. Tableau Prep flows and `.hyper` contents are not parsed.
- Tested on Tableau 18.1 files and on synthetic edge cases. Older versions may differ.

## Next steps for the developer

1. Run the parser on a wider set of real workbooks, especially with joins, sorts and stories.
2. Decide whether the flat style list should become a per-sheet structure.
3. Add a schema version check against `parser_version` in the output.
4. Decide on a stable contract for `options` categories before other tools depend on them.

See `docs/developer_guide.md` before changing anything.
