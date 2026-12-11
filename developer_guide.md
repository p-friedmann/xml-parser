# Developer guide

For whoever maintains the Tableau XML parser.

## Architecture

```
parse_workbook(path)                       src/tableau_parser.py
  ├─ load(path)                            read text (.twbx/.tdsx: read the inner .twb/.tds)
  │    ├─ close truncated <workbook>       flag truncated_export
  │    └─ wrap .tds root in a workbook     so the same code path applies
  ├─ parse_datasources(root)               sources, fields, calculated fields, parameters
  ├─ parse_worksheets(root)                sheets: shelves, color, filters, datasources
  ├─ parse_dashboards(root)                dashboards (zones), workbook-level actions
  ├─ cross-links                           dashboard <-> worksheet
  ├─ usage                                 used_by_worksheets per field, calc, parameter, source
  ├─ lineage                               source -> sheet, field -> calc, field -> sheet
  ├─ quality_flags, context_summary
  └─ options: extract_options(root)        src/tableau_options.py, 20 categories
```

Everything is built from one `ElementTree` root. There are no global states. The function returns a plain dictionary that can be serialized with `json.dumps`.

## Conventions

1. **Missing elements never raise.** Use `find()` with a `None` check, or `findall()` (returns an empty list). Missing values become `None` or `""`.
2. **Names are normalized with `short()`.** Tableau writes names like `[federated.x].[none:Sales:nk]`. `short()` returns `Sales`. Use it for every field reference you add.
3. **Lists are deduplicated with `dedupe()`.** Keep order.
4. **Keys are stable.** Do not rename keys in `report`, `datasources`, `fields`, `calculated_fields`, `parameters`, `worksheets`, `dashboards`, `actions`, `lineage`, `quality_flags`. Adding keys is fine.
5. **Option categories always exist.** `extract_options()` always returns all 20 keys, even when a category is empty. Consumers can rely on this.
6. **Values stay as written.** Do not convert types inside the parser, except for the explicit cases already in place (counts, flags).
7. **Prefer attribute access to text parsing.** The formula is kept as text; only references are extracted with a regular expression.

## Important Tableau XML facts

- The internal data source named `Parameters` holds parameters. It is skipped as a data source.
- Data sources are named `federated.<id>` and have a `caption` for display. Fields use the form `[federated.<id>].[<prefix>:<name>:<suffix>]`.
- Calculations in worksheets often refer to internal names such as `Calculation_1234…`. The parser's usage check can therefore miss references. Treat "not used" flags as candidates, not facts.
- Namespaced attributes such as `ns0:auto-column` appear on some elements. `_attrs()` in `tableau_options.py` drops them.
- A `.tds` file has `datasource` as its root element, not `workbook`.
- `.twbx` and `.tdsx` are ZIP archives. The inner file name can differ from the archive name.

## Adding an option category

1. Write a function in `src/tableau_options.py` that returns a list of flat dictionaries.
2. Register it in `extract_options()` with a new key.
3. Add a test in `tests/test_parser.py` using a small synthetic XML snippet.
4. Add a row to `docs/extraction_coverage.md` and the field list to `docs/json_schema.md`.
5. Update the count in `test_options_always_has_all_categories`.

## Adding a core field

1. Extend the relevant function in `src/tableau_parser.py`.
2. Keep the existing key names. Add a new key only.
3. Add a test.
4. Update `docs/json_schema.md`.
5. Bump `parser_version` in `parse_workbook()` if consumers need to detect the change.

## Testing

```powershell
python -m unittest discover -s tests -v
```

- The tests use synthetic XML. They do not depend on any Tableau file on disk.
- `test_sample_output_still_matches_schema` checks the sample output for the required top-level keys. Regenerate the sample when the schema changes.
- Before a release, run the parser on at least three real workbooks that use different features (joins, sorts, stories, multiple data sources). Compare the JSON against the previous version.

## Error handling

- `parse_workbook()` raises `xml.etree.ElementTree.ParseError` for files that are not XML (including empty files).
- A file with no closing `</workbook>` is repaired in memory and flagged. Other broken XML is not repaired.
- Callers processing many files should catch exceptions per file, as `report_to_powerbi.py` does.

## Performance

- The whole file is loaded into memory. The largest test file (735 KB) parses in well under a second.
- For very large workbooks (many MB), consider `ET.iterparse`. This would require reworking the cross-link and usage steps, which need the full tree.

## Known limitations for the next developer

- Container nesting is flat. If you need a layout tree, build it from `zone` parents in `parse_dashboards()`.
- Style rules are flat. Linking a palette to a sheet needs a rule that matches on the `field` attribute.
- The usage check (`used_by_worksheets`) matches by name. It does not follow `Calculation_…` aliases.
- Joins, sorts, reference lines, axes and stories are untested against real workbooks.

## Versioning

- `parser_version` in the output is the contract version. Increase it when a key is removed, renamed or changes meaning.
- Keep `docs/json_schema.md` and the sample output in step with the version.
