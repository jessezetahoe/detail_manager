"""Drive drop-out protection: masters that seem to vanish in bulk are kept until confirmed."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _support import dm

KIND = dm.SOURCE_PROJECTS


class TestHoldRule(unittest.TestCase):
    def test_rule(self):
        root = Path(tempfile.mkdtemp(prefix="dm_test_hold_"))
        try:
            self.assertEqual(dm._hold_reason(100, 0, [], root), "")
            self.assertEqual(dm._hold_reason(100, 5, [], root), "")        # a few removed: fine
            self.assertEqual(dm._hold_reason(20, 2, [], root), "")
            self.assertIn("6 of 20", dm._hold_reason(20, 6, [], root))      # many at once: hold
            self.assertEqual(dm._hold_reason(200, 15, [], root), "")       # under 10% of a big folder
            self.assertIn("could not be read", dm._hold_reason(100, 1, ["Z:/x: gone"], root))
            self.assertIn("stopped responding", dm._hold_reason(100, 1, [], root / "nope"))
        finally:
            shutil.rmtree(root, ignore_errors=True)


class TestHoldInIndex(unittest.TestCase):
    """Fake index rows for an empty temporary folder: the files 'vanished'."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="dm_test_dropout_"))
        self.con = dm.DB.connect()
        dm.INDEX_STATE.update({"total": 0, "done": 0, "errors": [], "held": []})

    def tearDown(self):
        for (lf,) in self.con.execute("SELECT layout_file FROM layout_files WHERE layout_file LIKE ?", (str(self.root) + "%",)).fetchall():
            dm.DB.remove_layout(self.con, lf)
        self.con.commit(); self.con.close()
        shutil.rmtree(self.root, ignore_errors=True)
        dm.INDEX_STATE.update({"errors": [], "held": []})

    def fake(self, n):
        for i in range(n):
            self.con.execute("INSERT INTO layout_files (layout_file, layout_filename, source_kind) VALUES (?,?,?)",
                             (str(self.root / f"{1000 + i} S1.layout"), f"{1000 + i} S1.layout", KIND))
        self.con.commit()

    def count(self):
        return self.con.execute("SELECT COUNT(*) FROM layout_files WHERE layout_file LIKE ?", (str(self.root) + "%",)).fetchone()[0]

    def run_index(self, confirm=False):
        dm._index_root(self.con, str(self.root), KIND, "", confirm)

    def test_many_gone_are_kept_then_removed_on_confirm(self):
        self.fake(12)
        self.run_index()
        self.assertEqual(self.count(), 12)
        held = dm.INDEX_STATE["held"]
        self.assertEqual((len(held), held[0]["count"], held[0]["can_confirm"]), (1, 12, True))
        dm.INDEX_STATE["held"] = []
        self.run_index(confirm=True)
        self.assertEqual(self.count(), 0)
        self.assertEqual(dm.INDEX_STATE["held"], [])

    def test_folder_changed_removes_masters_still_on_disk_elsewhere(self):
        other = Path(tempfile.mkdtemp(prefix="dm_test_other_"))
        try:
            f = other / "1999 S1.layout"; f.write_bytes(b"x")
            self.con.execute("INSERT INTO layout_files (layout_file, layout_filename, source_kind) VALUES (?,?,?)", (str(f), f.name, KIND))
            self.con.commit()
            self.run_index()
            self.assertEqual(self.con.execute("SELECT COUNT(*) FROM layout_files WHERE layout_file=?", (str(f),)).fetchone()[0], 0)
        finally:
            shutil.rmtree(other, ignore_errors=True)

    def test_one_gone_is_removed(self):
        self.fake(1)
        self.run_index()
        self.assertEqual(self.count(), 0)
        self.assertEqual(dm.INDEX_STATE["held"], [])

    def test_unreadable_folder_keeps_even_one_and_even_when_confirmed(self):
        self.fake(1)
        def walk(top, onerror=None, **kw):
            onerror(OSError(64, "The specified network name is no longer available", str(self.root / "sub")))
            return iter([(str(top), [], [])])
        with mock.patch.object(dm.os, "walk", walk):
            self.run_index(confirm=True)
        self.assertEqual(self.count(), 1)
        self.assertFalse(dm.INDEX_STATE["held"][0]["can_confirm"])
        self.assertTrue(any("could not be read" in e["error"] for e in dm.INDEX_STATE["errors"]))

    def test_drive_gone_while_listing_keeps_everything(self):
        self.fake(1)
        (self.root / "1757 S0.1.layout").write_bytes(b"x")
        real_is_file = Path.is_file
        def is_file(p):
            if p.name == "1757 S0.1.layout":
                raise OSError(64, "network name no longer available")
            return real_is_file(p)
        with mock.patch.object(Path, "is_file", is_file):
            self.run_index(confirm=True)
        self.assertEqual(self.count(), 1)
        self.assertFalse(dm.INDEX_STATE["held"][0]["can_confirm"])

    def test_drive_gone_mid_refresh_stops_cleanly(self):
        (self.root / "1757 S0.1.layout").write_bytes(b"x")
        real_stat = Path.stat
        calls = []
        def stat(p, *a, **k):
            if p.name == "1757 S0.1.layout":
                calls.append(1)
            if len(calls) == 2:   # listed fine, then gone when it is read
                calls.append(1)
                os.rename(self.root, str(self.root) + "_gone")   # the drive drops out
                raise OSError(64, "network name no longer available")
            return real_stat(p, *a, **k)
        try:
            with mock.patch.object(Path, "stat", stat):
                with self.assertRaises(FileNotFoundError) as cm:
                    self.run_index()
            self.assertIn("part-way", str(cm.exception))
        finally:
            if os.path.isdir(str(self.root) + "_gone"):
                os.rename(str(self.root) + "_gone", self.root)


if __name__ == "__main__":
    unittest.main()
