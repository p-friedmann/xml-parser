# Extraction coverage

What the parser extracts from a Tableau workbook's XML, where it lands in the JSON, and what it does not extract. Status reflects parser 0.3.

Status values:
- **Extracted:** parsed and stored in the JSON.
- **Extracted, untested:** implemented, but no real workbook in the test set uses it.
- **Not extracted:** present in the XML but not read. Candidates for future work.
- **Not in XML:** not in the file at all.

## Topics

| Topic | XML elements | JSON location | Status |
|---|---|---|---|
| Workbook metadata | `workbook` @version, @source-build | `report.tableau_version`, `report.source_build` | Extracted |
| Truncation | missing `</workbook>` | `report.truncated_export`, `quality_flags` | Extracted |
| Repository location | `repository-location` | none | Not extracted |
| Preferences | `preferences` | none | Not extracted |
| Document format flags | `document-format-change-manifest` | none | Not extracted |
| Data sources | `datasource`, `connection`, `named-connection` | `datasources[]` | Extracted |
| Source tables and columns | `relation` (type table), `column` | `options.source_schema` | Extracted |
| Joins | `relation` (type join), `expression` | `options.joins` | Extracted, untested |
| Extracts | `extract`, its `connection` | `options.extracts` | Extracted (file name only) |
| Fields | `column` @role, @type, @datatype, @aggregation | `fields[]` | Extracted |
| Field captions and aliases | `column` @caption, `alias` | `fields[].caption`, `options.aliases` | Extracted |
| Hidden fields and formats | `column` @hidden, @default-format | `options.field_formats` | Extracted |
| Calculations | `column` / `calculation` @formula | `calculated_fields[]` | Extracted |
| Calculation dependencies | formula references | `calculated_fields[].depends_on_fields`, `lineage` | Extracted |
| Parameters | `column` in the `Parameters` source, `member` | `parameters[]` | Extracted |
| Groups, sets, bins | `group`, `column-instance`, `bin`, `set` | `options.groups_sets_bins` | Extracted |
| Worksheets | `worksheet`, `table`, `rows`, `cols` | `worksheets[]` | Extracted |
| Mark type | `pane` / `mark` @class | `worksheets[].mark_type` | Extracted |
| Color encoding | `encodings` / `color` | `worksheets[].color` | Extracted |
| All other encodings | `encodings` (size, label, tooltip, detail, shape, text, ...) | `options.encodings` | Extracted |
| Worksheet filters | `filter` @class, @column, `groupfilter` | `worksheets[].filters`, `options.worksheet_filters` | Extracted |
| Top N | `filter` with a top function | `options.worksheet_filters` (function attribute) | Extracted, untested |
| Sorts | `sort` | `options.worksheet_sorts` | Extracted, untested |
| Reference lines | `reference-line` | `options.reference_lines` | Extracted, untested |
| Axes | `axis` | `options.axes` | Extracted, untested |
| Titles | `layout-options` / `title` | `options.titles` | Extracted |
| Dashboards | `dashboard`, `size` | `dashboards[]` | Extracted |
| Zones | `zone` @type-v2, @param, @name, position | `dashboards[].zones`, `options.dashboard_zones` | Extracted |
| Container nesting | nested `zone` elements | none (flat list) | Not extracted |
| Device layouts | `devicelayout`, `size` | `options.device_layouts` | Extracted |
| Actions | `action`, `activation`, `source`, `command`, `param` | `actions[]`, `options.actions_detail` | Extracted |
| Action targets | `param` name="target" | `options.actions_detail[].params` | Extracted |
| Styles | `style`, `style-rule`, `format` | `options.styles` (flat) | Extracted |
| Color palettes | `color-palette`, `encoding` @palette, `map` @to | `options.colors_palettes` | Extracted |
| Palette per sheet | style rules per sheet | none | Not extracted |
| Fonts | `run` @fontname, @fontsize, @bold | `options.fonts` | Extracted |
| Windows | `window`, `viewpoint` | `options.windows_viewpoints` | Extracted |
| Zoom states | `zoom` | none | Not extracted |
| Stories | `story`, `story-point` | `options.stories` | Extracted, untested |
| Lineage | derived | `lineage[]` | Extracted |
| Quality flags | derived | `quality_flags[]` | Extracted |
| Context summary | derived | `context_summary` | Extracted |
| User filters | `user-filter` | none | Not extracted |
| Custom SQL text | `relation` with query text | none | Not extracted |
| Tooltip text | `formatted-text` in tooltips | none | Not extracted |
| Shared views | `shared-views` | none | Not extracted |

## Not in the XML at all

| Information | Where it is |
|---|---|
| Row data, extract contents | `.hyper` files inside a `.twbx` (only the file name is in the XML) |
| Usage statistics, view counts | Tableau Server or Cloud REST or Metadata API |
| Owners, permissions, projects | Tableau Server or Cloud REST API |
| Refresh schedules | Tableau Server or Cloud API |
| Rendered appearance | Not stored; must be rendered by Tableau |
| Business intent | Not stored; must come from the author or documentation |

## Options categories

Each category in `options` is a list. Records are flat dictionaries. Field names per category:

| Category | Record fields |
|---|---|
| `source_schema` | `table`, `column`, `datatype`, `ordinal` |
| `joins` | `join`, `keys` |
| `extracts` | `enabled`, `type`, `file` |
| `groups_sets_bins` | `kind` (group, column_instance, bin, set), `name`, plus `function`, `source`, `derivation` or `size` where applicable |
| `aliases` | `datasource`, `field`, `key`, `value` |
| `field_formats` | `field`, `hidden`, `default_format` |
| `worksheet_sorts` | `worksheet` plus the sort attributes |
| `reference_lines` | `worksheet` plus the element attributes |
| `axes` | `worksheet` plus the element attributes |
| `encodings` | `worksheet`, `channel`, `column` |
| `worksheet_filters` | `worksheet`, `column`, `class`, `function`, `members` |
| `titles` | `worksheet`, `text`, `font`, `size` |
| `dashboard_zones` | `dashboard`, `zone_id`, `type`, `param`, `name`, `x`, `y`, `w`, `h`, `text` |
| `device_layouts` | `dashboard`, `device`, `size` |
| `actions_detail` | `name`, `activation`, `source_type`, `source_worksheet`, `command`, `params` |
| `styles` | `element`, `attr`, `value`, `field` |
| `colors_palettes` | `kind` (palette, palette_ref, color_stop), `name`, `colors` or `field`, `type` |
| `fonts` | `text`, `font`, `size`, `bold` |
| `windows_viewpoints` | `name`, `class`, `viewpoints` |
| `stories` | `name`, `points` |
