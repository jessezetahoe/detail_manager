"""Old Projects: job LayOut files as a second, separate source (backlog O1 to O4).

Uses the job files in tests/fixtures/projects (local only, not in git).
"""
import re
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import _support
from _support import FIXTURES, ROOT, dm, parse

PROJECTS = ROOT / "tests" / "fixtures" / "projects"


def project_files():
    return sorted(PROJECTS.glob("*.layout")) if PROJECTS.is_dir() else []


def require_projects(test):
    return unittest.skipUnless(project_files() and list(FIXTURES.glob("*.layout")), "needs tests/fixtures/projects and company fixtures")(test)


class TestJobNames(unittest.TestCase):
    def test_job_number(self):
        self.assertEqual(dm.job_number("1757 S0.1.layout"), "1757")
        self.assertEqual(dm.job_number("1875 S2.1-S2.4.layout"), "1875")
        self.assertEqual(dm.job_number("(03) FLR TO FLR.layout"), "")
        self.assertEqual(dm.job_number("12 short.layout"), "")

    def test_job_number_from_job_folder(self):
        self.assertEqual(dm.job_number_for("Z:/Jobs Details/1875/1875 S2.1.layout"), "1875")
        self.assertEqual(dm.job_number_for("Z:/Jobs Details/1875 Smith Residence/Details.layout"), "1875")
        self.assertEqual(dm.job_number_for("Z:\\Jobs Details\\1926\\Sheets\\S2.layout"), "1926")
        self.assertEqual(dm.job_number_for("Z:/Jobs Details/misc/Details.layout"), "")

    def test_backup_files_are_skipped(self):
        for n in ("Backup of (01) FND CONC WSP.layout", "backup of 1875 S2.1.layout", "1875 S2.1~.layout", "~$temp.layout"):
            self.assertTrue(dm.is_skipped_file(n), n)
        for n in ("(01) FND CONC WSP.layout", "1875 S2.1-S2.4.layout", "Backups Index.layout"):
            self.assertFalse(dm.is_skipped_file(n), n)

    def test_sheet_label(self):
        self.assertEqual(dm.sheet_label({"page_name": "S2.6", "layout_filename": "1875 S2.5-S2.8.layout"}), "S2.6")
        self.assertEqual(dm.sheet_label({"page_name": "", "layout_filename": "1757 S0.1.layout"}), "S0.1")

    def test_default_scene_names(self):
        for n in ("Scene 3", "scene", "Page 2", "Last saved SketchUp View", "", "  "):
            self.assertTrue(dm.is_default_scene(n), n)
        for n in ("King Stud Blw", "Floor to Floor", "Scene at Garage"):
            self.assertFalse(dm.is_default_scene(n), n)

    def test_title_after_nts_and_fallbacks(self):
        t = dm.infer_title_with_source
        self.assertEqual(t(["N.T.S.", "Shear Transfer @ Depressed Shower", "801"], ["Last saved SketchUp View"], ""), ("Shear Transfer @ Depressed Shower", "drawing"))
        self.assertEqual(t(["Title Before", "N.T.S.", "Title After"], [], ""), ("Title Before", "drawing"))  # library order wins
        self.assertEqual(t(["<>", "EQ", "SIDE VIEW"], ["Scene 3"], "S2.5"), ("SIDE VIEW", "text"))
        self.assertEqual(t(["<>", "1/4"], ["Scene 3"], "S2.5"), ("S2.5", "page"))

    def test_model_tags(self):
        cfg = dm.DB.get_config()
        dm.DB.save_config({"library_root": "Z:/Google Drive/ZE Library/ZE Scrapbooks"})
        try:
            self.assertEqual(dm.model_tags(["Z:/Google Drive/ZE Library/ZE Scrapbooks/_Models/(02) FLR TO FND/x.skp"]), ["Library model"])
            self.assertEqual(dm.model_tags(["Z:\\Google Drive\\ZE Sketchup\\ZE Detail Scrapbooks\\Details\\_Models\\a.skp"]), ["Old library model"])
            self.assertEqual(dm.model_tags(["Z:/Google Drive/ZE Sketchup/ZE Custom Job Details/1875/a.skp", ""]), ["Custom model"])
        finally:
            dm.DB.save_config({"library_root": cfg.get("library_root", "")})


@require_projects
class TestProjectFiles(unittest.TestCase):
    def test_detection_on_job_files(self):
        total = skipped = drawn = 0
        for p in project_files():
            with self.subTest(file=p.name):
                summary, details = parse(p)
                self.assertGreater(len(details), 0)
                ids = [v["viewport_id"] for d in details for v in d["viewports"]]
                self.assertEqual(len(ids), len(set(ids)))
                total += len(details); skipped += summary["skipped_viewports"]
                for d in details:
                    self.assertFalse(dm.is_default_scene(d["display_title"]), d["display_title"])
                    if d["display_title"] not in [v["scene_name"] for v in d["viewports"]]:
                        drawn += 1
        self.assertGreater(total, 0)
        self.assertGreaterEqual(drawn / total, 0.95, f"{drawn}/{total} details with a drawn title")

    def test_details_off_the_sheet_are_left_out(self):
        import zipfile, xml.etree.ElementTree as ET
        off = 0
        for p in project_files():
            with zipfile.ZipFile(p) as z:
                pi = ET.fromstring(z.read("document.xml")).find(".//ld:pageInfo", dm.NS)
            w, h = float(pi.get("width")), float(pi.get("height"))
            summary, details = parse(p)
            off += summary["off_sheet_details"]
            for d in details:
                x1, y1, x2, y2 = d["bounds"]
                self.assertTrue(x2 > 0 and x1 < w and y2 > 0 and y1 < h, f"{p.name}: {d['display_title']} is off the sheet")
        self.assertGreater(off, 0, "the sample job files have details parked off the sheet")

    def test_known_title_after_nts(self):
        p = PROJECTS / "1757 S0.8.layout"
        if not p.exists():
            self.skipTest("sample not present")
        titles = [d["display_title"] for d in parse(p)[1]]
        self.assertIn("Shear Transfer @ Depressed Shower Parallel", titles)


@require_projects
class TestTwoSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dm.index_library(str(FIXTURES), str(PROJECTS))
        cls.state = dict(dm.INDEX_STATE)

    @classmethod
    def tearDownClass(cls):
        empty = Path(tempfile.mkdtemp(prefix="dm_test_noproj_"))
        dm.index_library(str(FIXTURES), str(empty), confirm_removal=True)  # removes the Old Projects entries again
        shutil.rmtree(empty, ignore_errors=True)
        _support._INDEXED = False

    def test_refresh_reads_both(self):
        self.assertEqual(self.state["errors"], [])
        self.assertIn("Non-Library:", self.state["message"])

    def test_sources_stay_separate(self):
        lib = dm.search_details("")
        self.assertTrue(lib)
        self.assertEqual({r["source_kind"] for r in lib}, {"library"})
        proj = dm.search_details("", src="projects")
        self.assertTrue(proj)
        self.assertEqual({r["source_kind"] for r in proj}, {"projects"})
        for r in proj:
            self.assertTrue(r["job_number"])
            self.assertIn("model_tags", r)

    def test_both_ranks_library_first_for_equal_matches(self):
        r = dm.search_details("continuous footing", src="both", limit=200)
        kinds = [x["source_kind"] for x in r]
        self.assertIn("library", kinds); self.assertIn("projects", kinds)
        self.assertEqual(kinds[0], "library")

    def test_jobs_and_categories(self):
        jobs = {j["job"]: j for j in dm.library_jobs()}
        expected = {dm.job_number(p.name) for p in project_files()}
        self.assertEqual(set(jobs), expected)
        self.assertEqual([j["job"] for j in dm.library_jobs()], sorted(expected, key=int, reverse=True))
        cats = {g["name"] for g in dm.library_categories()}
        self.assertNotIn("Other", cats)  # job files never land in the library categories
        some_job = next(iter(expected))
        r = dm.search_details("", src="projects", job=some_job, limit=500)
        self.assertTrue(r)
        self.assertEqual({x["job_number"] for x in r}, {some_job})
        self.assertEqual(dm.search_details("", category="Foundation", src="projects"), [])

    def test_skipped_viewports_in_diagnostics(self):
        d = dm.diagnostics()
        self.assertEqual(d["project_file_count"], len(project_files()))
        total_skipped = sum(parse(p)[0]["skipped_viewports"] for p in project_files())
        self.assertEqual(sum(f["skipped_viewports"] for f in d["skipped_viewports"]), total_skipped)

    def test_library_match_is_exact_model_and_scene(self):
        r = dm.search_details("", src="projects", limit=2000)
        for x in r:
            m = x["library_match"]
            if m:
                self.assertIn("Library model", x["model_tags"])
                con = dm.DB.connect()
                row = con.execute("SELECT 1 FROM details d JOIN layout_files lf ON lf.layout_file=d.layout_file WHERE d.detail_key=? AND COALESCE(lf.source_kind,'library')='library'", (m["detail_key"],)).fetchone()
                con.close()
                self.assertTrue(row)

    def _all_project_details(self):
        con = dm.DB.connect()
        rows = con.execute("SELECT d.detail_key, d.dup_key, d.ms_key, d.layout_file FROM details d JOIN layout_files lf ON lf.layout_file=d.layout_file WHERE lf.source_kind='projects'").fetchall()
        con.close()
        return rows

    def test_exact_duplicates_become_one_card_with_job_tally(self):
        rows = self._all_project_details()
        expected = {}
        for _, dup, _, lf in rows:
            expected.setdefault(dup, set()).add(dm.job_number_for(lf))
        r = dm.search_details("", src="projects", limit=100000)
        keys = [x["dup_key"] for x in r]
        self.assertEqual(len(keys), len(set(keys)), "a duplicate is shown twice")
        self.assertEqual(set(keys), set(expected))
        copies = 0
        for item in r:
            self.assertEqual(item["job_count"], len(expected[item["dup_key"]]))
            self.assertEqual({j["job"] for j in item["jobs"]}, expected[item["dup_key"]])
            copies += sum(len(j["copies"]) for j in item["jobs"])
        self.assertEqual(copies, len(rows), "every copy is reachable from its card")
        self.assertTrue(any(x["job_count"] > 1 for x in r), "sample should have details shared by jobs")

    def test_newest_job_first(self):
        r = dm.search_details("", src="projects", sort="newest_job", limit=500)
        newest = [dm.newest_job_number(x) for x in r]
        self.assertGreater(len(set(newest)), 1, "fixtures cover several jobs")
        self.assertEqual(newest, sorted(newest, reverse=True))
        # paging keeps the order
        a = [x["detail_key"] for x in dm.search_details("", src="projects", sort="newest_job", limit=40)]
        b = [x["detail_key"] for x in dm.search_details("", src="projects", sort="newest_job", limit=20)] + \
            [x["detail_key"] for x in dm.search_details("", src="projects", sort="newest_job", limit=20, offset=20)]
        self.assertEqual(a, b)
        both = dm.search_details("", src="both", sort="newest_job", limit=500)
        nb = [dm.newest_job_number(x) for x in both]
        self.assertEqual(nb, sorted(nb, reverse=True))
        self.assertEqual(dm.newest_job_number({"source_kind": "library"}), -1)
        # every card shows (and opens) its newest job's copy
        for card in r:
            if card["job_number"].isdigit():
                self.assertEqual(int(card["job_number"]), dm.newest_job_number(card))
                self.assertIn(card["detail_key"], [c["detail_key"] for c in card["jobs"][0]["copies"]])

    def test_most_used_first(self):
        r = dm.search_details("", src="projects", sort="most_used", limit=100000)
        counts = [x["job_count"] for x in r]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_both_hides_job_copies_of_library_details(self):
        both = dm.search_details("", src="both", limit=100000)
        self.assertFalse([x for x in both if x["source_kind"] == "projects" and x.get("library_match")])
        proj = dm.search_details("", src="projects", limit=100000)
        matched = [x for x in proj if x.get("library_match")]
        self.assertTrue(matched, "sample should contain job copies of library details")
        lib = {x["detail_key"]: x for x in both if x["source_kind"] == "library"}
        for m in matched:
            lib_item = lib.get(m["library_match"]["detail_key"])
            if lib_item is None:  # another library detail with the same models and scenes
                continue
            for j in m["jobs"]:
                self.assertIn(j["job"], lib_item["used_in_jobs"])

    def test_keys_are_stable_and_never_empty(self):
        rows = self._all_project_details()
        self.assertTrue(all(r[1] for r in rows))
        p = min(project_files(), key=lambda p: p.stat().st_size)
        a = [d["dup_key"] for d in parse(p)[1]]
        b = [d["dup_key"] for d in parse(p)[1]]
        self.assertEqual(a, b)

    def test_open_detail_from_a_job_file(self):
        smallest = min(project_files(), key=lambda p: p.stat().st_size)
        con = dm.DB.connect()
        row = con.execute("SELECT detail_key, viewport_count FROM details WHERE layout_file=? ORDER BY viewport_count DESC LIMIT 1", (str(smallest),)).fetchone()
        con.close()
        out = dm.build_staging(row[0])
        try:
            with zipfile.ZipFile(out) as z:
                pages = [n for n in z.namelist() if n.startswith("pages/") and n.endswith(".xml")]
                self.assertEqual(len(pages), 1)
        finally:
            out.unlink(missing_ok=True)

    def test_unreachable_projects_folder_keeps_library_and_old_projects(self):
        before = dm.diagnostics()
        gone = str(PROJECTS) + "_not_there"
        dm.index_library(str(FIXTURES), gone)
        s = dict(dm.INDEX_STATE)
        self.assertIn("NOT reachable", s["message"])
        after = dm.diagnostics()
        self.assertEqual((after["detail_count"], after["project_file_count"]), (before["detail_count"], before["project_file_count"]))
        self.assertTrue(any("Non-Library Details skipped" in x["message"] for x in after["log"]))


if __name__ == "__main__":
    unittest.main()
