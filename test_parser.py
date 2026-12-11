"""Unit tests for the Tableau XML parser. Standard library only.

Run from the handover folder:
    python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import tableau_parser as tp  # noqa: E402
from tableau_options import extract_options  # noqa: E402

HEADER = "<?xml version='1.0' encoding='utf-8' ?>\n"

WORKBOOK = HEADER + """<workbook version='18.1' source-build='2024.3.4'>
  <datasources>
    <datasource name='federated.abc' caption='Sales DB'>
      <connection class='federated'>
        <named-connection name='excel.1'><connection class='excel-direct' filename='C:/data/sales.xlsx' /></named-connection>
      </connection>
      <column name='[Sales]' caption='Sales' datatype='real' role='measure' type='quantitative' aggregation='sum' />
      <column name='[Region]' caption='Region' datatype='string' role='dimension' type='nominal' />
      <column name='[Margin]' caption='Margin' datatype='real' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Profit])/SUM([Sales])' />
      </column>
    </datasource>
    <datasource name='Parameters'>
      <column name='[Parameter 1]' caption='Switch' datatype='integer' role='measure' type='quantitative' value='2'>
        <calculation class='tableau' formula='2' />
        <members><member alias='One' value='1' /><member alias='Two' value='2' /></members>
      </column>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Bars'>
      <table>
        <view><datasources><datasource name='federated.abc' /></datasources></view>
        <panes><pane><mark class='Bar' /><encodings><color column='[federated.abc].[Region]' /></encodings></pane></panes>
        <rows>[federated.abc].[Region]</rows>
        <cols>[federated.abc].[sum:Sales:qk]</cols>
      </table>
    </worksheet>
    <worksheet name='Orphan'><table /></worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Main'>
      <size maxwidth='1200' maxheight='800' />
      <zones>
        <zone id='1' type-v2='layout-basic' x='0' y='0' w='100000' h='100000'>
          <zone id='2' name='Bars' type-v2='layout-basic' x='0' y='0' w='50000' h='50000' />
        </zone>
      </zones>
    </dashboard>
  </dashboards>
  <actions>
    <action name='[Action1]' caption='Filter by region'>
      <activation type='on-select' />
      <source type='sheet' worksheet='Bars' />
      <command command='tsc:tsl-filter'><param name='target' value='Bars' /></command>
    </action>
  </actions>
</workbook>
"""


def write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def parse_text(self, text, name="report.twb"):
        return tp.parse_workbook(write(self.tmp / name, text))

    def test_core_counts(self):
        r = self.parse_text(WORKBOOK)
        self.assertEqual(r["report"]["tableau_version"], "18.1")
        self.assertEqual(r["report"]["counts"]["fields"], 2)
        self.assertEqual(r["report"]["counts"]["calculated_fields"], 1)
        self.assertEqual(r["report"]["counts"]["parameters"], 1)
        self.assertEqual(r["report"]["counts"]["worksheets"], 2)
        self.assertFalse(r["report"]["truncated_export"])

    def test_calculation_dependencies(self):
        r = self.parse_text(WORKBOOK)
        margin = r["calculated_fields"][0]
        self.assertEqual(margin["name"], "Margin")
        self.assertEqual(margin["depends_on_fields"], ["Profit", "Sales"])

    def test_shelf_references_strip_prefixes(self):
        r = self.parse_text(WORKBOOK)
        bars = next(w for w in r["worksheets"] if w["name"] == "Bars")
        self.assertEqual(bars["rows"], ["Region"])
        self.assertEqual(bars["columns"], ["Sales"])
        self.assertEqual(bars["color"], "Region")
        self.assertEqual(bars["dashboards"], ["Main"])

    def test_quality_flags_for_unplaced_sheet(self):
        r = self.parse_text(WORKBOOK)
        codes = {(f["code"], f["object"]) for f in r["quality_flags"]}
        self.assertIn(("unused_worksheet", "Orphan"), codes)

    def test_lineage_contains_calc_dependency(self):
        r = self.parse_text(WORKBOOK)
        self.assertIn({"from": "Sales", "to": "Margin", "to_type": "calculated_field"}, r["lineage"])

    def test_options_always_has_all_categories(self):
        r = self.parse_text(WORKBOOK)
        self.assertEqual(len(r["options"]), 20)
        self.assertEqual(len(r["options"]["actions_detail"]), 1)
        self.assertEqual(r["options"]["actions_detail"][0]["source_worksheet"], "Bars")
        self.assertEqual(len(r["options"]["source_schema"]), 0)  # no relation elements

    def test_empty_workbook_gives_empty_lists(self):
        r = self.parse_text(HEADER + "<workbook version='2024.1'></workbook>")
        self.assertEqual(r["report"]["counts"]["worksheets"], 0)
        self.assertEqual(r["quality_flags"], [])
        self.assertEqual(len(r["options"]), 20)

    def test_truncated_workbook_is_closed_and_flagged(self):
        r = self.parse_text(WORKBOOK.replace("</workbook>", ""))
        self.assertTrue(r["report"]["truncated_export"])
        self.assertTrue(any(f["code"] == "truncated_export" for f in r["quality_flags"]))

    def test_bom_and_crlf(self):
        text = "\ufeff" + WORKBOOK.replace("\n", "\r\n")
        r = self.parse_text(text)
        self.assertEqual(r["report"]["counts"]["worksheets"], 2)

    def test_tds_data_source_file(self):
        tds = HEADER + ("<datasource formatted-name='x' version='18.1'>"
                        "<connection class='csv' filename='a.csv'/>"
                        "<column name='[a]' datatype='string' role='dimension' type='nominal'/>"
                        "<column name='[c]' datatype='real' role='measure' type='quantitative'>"
                        "<calculation class='tableau' formula='SUM([a])'/></column>"
                        "</datasource>")
        r = self.parse_text(tds, name="source.tds")
        self.assertEqual(r["report"]["counts"]["data_sources"], 1)
        self.assertEqual(r["report"]["counts"]["calculated_fields"], 1)
        self.assertFalse(r["report"]["truncated_export"])

    def test_twbx_archive(self):
        twbx = self.tmp / "packed.twbx"
        with zipfile.ZipFile(twbx, "w") as z:
            z.writestr("packed.twb", WORKBOOK)
        r = tp.parse_workbook(twbx)
        self.assertEqual(r["report"]["counts"]["worksheets"], 2)

    def test_empty_file_raises(self):
        with self.assertRaises(Exception):
            self.parse_text("")

    def test_name_helpers(self):
        self.assertEqual(tp.short("[federated.x].[none:Sales:nk]"), "Sales")
        self.assertEqual(tp.short("[Sales]"), "Sales")
        self.assertEqual(tp.dedupe(["a", "", "a", "b"]), ["a", "b"])

    def test_sample_output_still_matches_schema(self):
        sample = Path(__file__).resolve().parents[1] / "sample" / "superstore_parsed.json"
        if not sample.exists():
            self.skipTest("sample output not present")
        d = json.loads(sample.read_text(encoding="utf-8"))
        for key in ("report", "datasources", "fields", "calculated_fields", "parameters",
                    "worksheets", "dashboards", "actions", "lineage", "quality_flags",
                    "context_summary", "options"):
            self.assertIn(key, d)


if __name__ == "__main__":
    unittest.main()
