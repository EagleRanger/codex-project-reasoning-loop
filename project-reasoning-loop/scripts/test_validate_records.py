"""Offline record-boundary regressions. No project or live state required."""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import validate_records as vr


def example():
    fields = {"Status": "approved", "Date": "2026-01-01", "Tags": "test",
              "Origin-Projects": "one, two", "Origin-Lessons": "LES-20260101-001"}
    parts = ["## GRC-20260101-001: example"]
    parts.extend(f"**{k}:** {v}" for k, v in fields.items())
    parts.extend(f"### {s}\ncontent" for s in sorted(vr.REQUIRED["GRC"]["sections"]))
    return "\n".join(parts) + "\n"


class RecordBoundaries(unittest.TestCase):
    def check(self, contents):
        output = io.StringIO()
        with patch.object(sys, "argv", ["check"]), \
                patch.object(Path, "exists", lambda p: p.name != "PROJECT_LOOP.md"), \
                patch.object(Path, "read_text", lambda p, **kw: contents if p.name.startswith("GLOBAL") else ""), \
                contextlib.redirect_stdout(output):
            code = vr.main()
        return code, output.getvalue()

    def test_header_variants(self):
        for separator in [": ", "：", " — ", " - ", " "]:
            with self.subTest(separator=separator):
                code, out = self.check(example().replace(": example", separator+"example"))
                self.assertEqual(code, 0)
                self.assertIn("1 structured record", out)

    def test_empty_or_missing(self):
        for key, text in [("empty section", "### Evidence\n  \n"),
                          ("missing section", "")]:
            code, out = self.check(example().replace("### Evidence\ncontent\n", text))
            self.assertEqual(code, 1)
            self.assertIn(key+" Evidence", out)
        code, out = self.check(example().replace("**Status:** approved", "**Status:** "))
        self.assertEqual(code, 1)
        self.assertIn("empty field Status", out)

    def test_no_leak(self):
        first = example().replace("### Evidence\ncontent\n", "")
        for heading in ["GRC-20260102-001 — other", "GRC-20260102-002：旧例",
                        "LES-20260102-CUSTOM: task"]:
            code, out = self.check(first + "## " + heading + "\n### Evidence\nother\n")
            self.assertEqual(code, 1)
            self.assertIn("001: missing section Evidence", out)

    def test_unvalidated_not_counted(self):
        legacy = "## GRC-20260102-001 — other\nsummary\n"
        code, out = self.check(example()+legacy)
        self.assertEqual(code, 0)
        self.assertIn("1 unvalidated legacy", out)
        self.assertNotIn("Validation passed", out)
        self.assertEqual(self.check(legacy)[0], 1)

    def test_fenced_example_cannot_supply_fields(self):
        for delimiter in ["```", "~~~~"]:
            block = delimiter + "markdown\n## GRC-20260102-002: sample\n### Evidence\n**Origin-Projects:** one, two\n" + delimiter
            for text in [example().replace("### Evidence\ncontent", ""),
                         example().replace("one, two", "one")]:
                self.assertEqual(self.check(text + block)[0], 1)
            self.assertIn("1 structured record", self.check(example()+block)[1])
            only_field = block.replace("## GRC-20260102-002: sample\n", "")
            self.assertEqual(self.check(example().replace("one, two", "one")+only_field)[0], 1)
            self.assertEqual(self.check(example().replace("### Evidence\ncontent", "")+only_field)[0], 1)

    def test_historical_heading_closes_previous_record(self):
        old=example().replace("### Evidence\ncontent\n","")
        for heading in ("LESSON-20260102-LEGACY","POLICY-20260102-CHANGE","Historical notes"):
            tail="## "+heading+"\n### Evidence\nother\n**Status:** rejected\n"
            code,out=self.check(old+tail)
            self.assertEqual(code,1)
            self.assertIn("001: missing section Evidence",out)
            code,out=self.check(example()+tail)
            self.assertEqual(code,0)
            self.assertNotIn("duplicate field Status",out)
        entries=vr.split_entries(example()+"## LESSON-20260102-LEGACY\nlegacy")
        self.assertEqual([x[0] for x in entries],["GRC-20260101-001","LESSON-20260102-LEGACY"])

    def test_duplicate_authority_is_not_last_writer_wins(self):
        text=example().replace("**Status:** approved","**Status:** rejected\n**Status:** approved")
        code,out=self.check(text)
        self.assertEqual(code,1)
        self.assertIn("duplicate field Status",out)
        code,out=self.check(example()+"\n### Evidence\nsecond\n")
        self.assertEqual(code,1)
        self.assertIn("duplicate section Evidence",out)

    def test_project_loop_fences_and_lane_boundary(self):
        fields={"Loop ID":"loop","Status":"active","Global loop":"project-reasoning-loop","Updated":"2026-12-31"}
        text="\n".join([f"**{k}:** {v}" for k,v in fields.items()]+
                       [f"## {s}\ncontent" for s in sorted(vr.PROJECT_LOOP_SECTIONS)])
        lane="\n## Task lanes and handoff\n"+"\n".join(sorted(vr.TASK_LANE_MARKERS))
        def check(value):
            with patch.object(Path,"read_text",return_value=value):
                return vr.validate_project_loop(Path("PROJECT_LOOP.md"),True)
        self.assertFalse(check(text+lane))
        fake=text+"\n## Task lanes and handoff\n~~~text\n"+"\n".join(vr.TASK_LANE_MARKERS)+"\n~~~"
        self.assertEqual(len(check(fake)),len(vr.TASK_LANE_MARKERS))
        self.assertIn("PROJECT_LOOP.md: missing section Task lanes and handoff",check(text+"\n```markdown"+lane+"\n```"))
        self.assertTrue(any("task-lane section missing marker" in e for e in check(text+lane.split("\n",2)[0]+"\n## Task lanes and handoff\nempty\n## elsewhere\n"+"\n".join(vr.TASK_LANE_MARKERS))))
        self.assertTrue(any("duplicate field Status" in e for e in check("**Status:** retired\n"+text+lane)))
        self.assertTrue(any("duplicate section Authority map" in e for e in check(text+lane+"\n## Authority map\nother")))
        self.assertTrue(any("missing field Status" in e for e in check(text.replace("**Status:** active","\n```\n**Status:** active\n```")+lane)))

    def test_preserve_promotion_and_id_checks(self):
        for text in [example(), example().replace(": example", " — legacy")]:
            self.assertEqual(self.check(text.replace("one, two", "one"))[0], 1)
            self.assertEqual(self.check(example()+text)[0], 1)


if __name__ == "__main__":
    unittest.main()
