# JSON schema

Output of `parse_workbook(path)`, also written by `python src/tableau_parser.py <in> <out.json>`.
Example: `sample/superstore_parsed.json`. Version of this schema: `parser_version` (currently `0.3`).

## Top level

| Key | Type | Description |
|---|---|---|
| `source_file` | string | File name of the input |
| `source_type` | string | Always `tableau_workbook`, also for `.tds` files |
| `parser_version` | string | Parser version that produced the output |
| `report` | object | Metadata and counts (see below) |
| `datasources` | list | Data sources, excluding the internal `Parameters` source |
| `fields` | list | Raw fields (not calculations, not parameters) |
| `calculated_fields` | list | Calculations, with formulas and dependencies |
| `parameters` | list | Parameters from the internal `Parameters` source |
| `worksheets` | list | Sheets with shelves, encodings and filters |
| `dashboards` | list | Dashboards with zones and the sheets placed on them |
| `actions` | list | Workbook-level actions (name, type, source) |
| `lineage` | list | Links between objects, deduplicated |
| `quality_flags` | list | Automatic findings |
| `context_summary` | string | Short generated description of the workbook |
| `options` | object | 20 option categories, each a list (see below). Always contains all 20 keys, even when empty |

## report

| Key | Description |
|---|---|
| `name` | File name without extension |
| `tableau_version` | Value of `version` on the root element |
| `source_build` | Value of `source-build`, if present |
| `truncated_export` | `true` if the file lacked its closing `</workbook>` tag |
| `counts` | Number of items: `data_sources`, `fields`, `calculated_fields`, `parameters`, `worksheets`, `dashboards`, `actions` |

## datasources[]

| Key | Description |
|---|---|
| `id` | Internal name, for example `federated.10nnk8…` |
| `name` | Caption if present, otherwise the internal name |
| `connection` | `{class, server, database, file}`. Empty values are `""` |
| `tables` | Table names from `relation` elements |
| `used_by_worksheets` | Worksheets that reference this source |

## fields[]

| Key | Description |
|---|---|
| `name` | Internal short name (prefixes such as `none:` and `sum:` removed) |
| `caption` | Display name, falls back to `name` |
| `datasource` | `id` of the owning data source |
| `datatype`, `role`, `type`, `aggregation` | As written in the file (may be `null`) |
| `used_by_worksheets` | Worksheets that use the field in shelves or filters |

## calculated_fields[]

Same keys as `fields`, plus:

| Key | Description |
|---|---|
| `formula` | Formula text as written |
| `depends_on_fields` | Field names referenced in the formula, deduplicated |

## parameters[]

| Key | Description |
|---|---|
| `name`, `datatype`, `default` | `default` is the `value` attribute as text |
| `allowed` | `{type: "list", members: [...]}` or `{type: "any"}` |
| `used_by_worksheets` | Currently always filled from worksheet references |

## worksheets[]

| Key | Description |
|---|---|
| `name` | Sheet name |
| `mark_type` | `Automatic`, `Bar`, `Line`, `Text`, ... |
| `rows`, `columns` | Field names on the row and column shelves |
| `color` | Field name on the color encoding, or `null` |
| `filters` | `[{field, type, scope}]` |
| `datasources` | Data source ids used by the sheet |
| `dashboards` | Dashboards that contain the sheet |

## dashboards[]

| Key | Description |
|---|---|
| `name` | Dashboard name |
| `size` | `{width, height}` as text, from `maxwidth` and `maxheight` |
| `zones` | `[{type, ref, x, y, w, h}]`. `ref` is the sheet name, empty for containers |
| `worksheets` | Sheets placed on the dashboard |

## actions[]

| Key | Description |
|---|---|
| `name` | Caption, or internal name |
| `type` | Tag of the first child element (for example `activation`) |
| `source` | `source` attribute of the first child |

## lineage[]

`{from, to, to_type}`. `to_type` is `worksheet` or `calculated_field`.

## quality_flags[]

`{severity, code, object, message}`. Codes in use: `truncated_export`, `unused_worksheet`, `unused_calculations`. Severities: `warning`, `info`.

## options

Each key is a list of records. Records are flat dictionaries. The fields are listed in `docs/extraction_coverage.md`.

| Category | Content |
|---|---|
| `source_schema` | Columns of source tables |
| `joins` | Join type and keys |
| `extracts` | Extract enabled flag, type, file name |
| `groups_sets_bins` | Groups, column instances, bins, sets |
| `aliases` | Value aliases per field |
| `field_formats` | Hidden fields and default formats |
| `worksheet_sorts` | Sorts per sheet |
| `reference_lines` | Reference lines per sheet |
| `axes` | Axis attributes per sheet |
| `encodings` | Channel encodings per sheet |
| `worksheet_filters` | Filters per sheet, with member count |
| `titles` | Sheet titles with font and size |
| `dashboard_zones` | Zones with id, type, parameter, position, text |
| `device_layouts` | Device layouts with size |
| `actions_detail` | Activation, source sheet, command, parameters |
| `styles` | Flat list of style rules: element, attr, value, field |
| `colors_palettes` | Palettes, palette references, color stops |
| `fonts` | Text runs with font, size, bold |
| `windows_viewpoints` | Windows and their viewpoint names |
| `stories` | Stories and their story points |

## Stability

- Keys listed above are stable within a parser version.
- Adding keys is compatible. Removing or renaming keys requires a version change.
- Values are strings as written in the XML unless noted. Convert numbers and booleans in the consumer.
