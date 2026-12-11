# -*- coding: utf-8 -*-
"""Test du correctif bika.coa : chaque rapport garde ses propres metadonnees."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from liberia_lis.patches_coa import copy_metadata  # noqa: E402


class FakeStorage(object):
    def __init__(self):
        self.stored = []

    def store(self, pdf, html, uids, metadata=None, csv_text=None, coa_num=None):
        self.stored.append(metadata)  # garde la reference, comme le vrai stockage
        return [metadata]


class TestCopyMetadata(unittest.TestCase):

    def run_loop(self, storage):
        # meme boucle que bika.coa ajax.py : un seul dict, modifie a chaque tour
        metadata = {"template": "bika.coa:Single.pt"}
        for uids in (["uid-1"], ["uid-2"], ["uid-3"]):
            metadata["contained_requests"] = uids
            storage.store("pdf", "html", uids, metadata=metadata, csv_text="")
        return [m["contained_requests"] for m in storage.stored]

    def test_bug_without_patch(self):
        self.assertEqual(self.run_loop(FakeStorage()), [["uid-3"]] * 3)

    def test_each_report_keeps_its_samples(self):
        class Patched(FakeStorage):
            store = copy_metadata(FakeStorage.store)
        self.assertEqual(self.run_loop(Patched()),
                         [["uid-1"], ["uid-2"], ["uid-3"]])

    def test_wrap_only_once(self):
        once = copy_metadata(FakeStorage.store)
        self.assertIs(copy_metadata(once), once)

    def test_no_metadata(self):
        class Patched(FakeStorage):
            store = copy_metadata(FakeStorage.store)
        s = Patched()
        s.store("pdf", "html", [])
        self.assertEqual(s.stored, [None])


if __name__ == "__main__":
    unittest.main()
