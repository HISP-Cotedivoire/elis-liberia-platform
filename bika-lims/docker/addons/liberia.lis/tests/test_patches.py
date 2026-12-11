# -*- coding: utf-8 -*-
"""Tests du correctif de découpage LIS2-A (sans Plone). Lancer : python3 tests/test_patches.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from liberia_lis.patches import get_raw_records  # noqa: E402
from liberia_lis.patches import map_keywords  # noqa: E402
from liberia_lis.patches import get_value_at  # noqa: E402
from liberia_lis.patches import split_message  # noqa: E402
from liberia_lis.patches import wrap_import_result  # noqa: E402

# Message cobas c111 tel que senaite-astm-server l'envoie (format lis2a) :
# enregistrements séparés par \r, suivis de ETB (\x17), ETX (\x03) à la fin.
GATEWAY_MESSAGE = (
    "H|\\^&|||SENAITE^Roche^c111^4.2.2.1730^1^13147|||||host|RSUPL^REAL|P|1|20230803131713\r\x17"
    "P|1||\r\x17"
    "O|1||T20 10134GA D28^^6||S||||||N|||||||||||20230803131713|||F\r\x17"
    "R|1|^^^413|40.13|g/L||N||F||$SYS$||20230803131700\r\x17"
    "L|1|N\r\x03"
)


class GetRawRecordsTest(unittest.TestCase):

    def test_gateway_message(self):
        records = get_raw_records(GATEWAY_MESSAGE)
        self.assertEqual([r[0] for r in records], ["H", "P", "O", "R", "L"])
        self.assertTrue(records[3].startswith("R|1|^^^413|40.13|"))
        self.assertEqual(records[-1], "L|1|N")

    def test_line_feeds(self):
        self.assertEqual(get_raw_records("H|\\^&|\nR|1|\n"), ["H|\\^&|", "R|1|"])

    def test_crlf(self):
        self.assertEqual(get_raw_records("H|\\^&|\r\nR|1|\r\n"), ["H|\\^&|", "R|1|"])

    def test_keeps_empty_fields(self):
        # Seuls les bords sont nettoyés : les champs vides restent
        self.assertEqual(get_raw_records("P|1||\r"), ["P|1||"])


class MapKeywordsTest(unittest.TestCase):

    def test_no_map_unchanged(self):
        self.assertEqual(map_keywords({}, ["413"]), ["413"])

    def test_mapped(self):
        self.assertEqual(map_keywords({"keyword_map": {"413": "ALB"}}, ["413"]), ["ALB"])

    def test_unmapped_kept_by_default(self):
        self.assertEqual(map_keywords({"keyword_map": {"413": "ALB"}}, ["999"]), ["999"])

    def test_unmapped_dropped(self):
        conf = {"keyword_map": {"413": "ALB"}, "keep_unmapped_keywords": False}
        self.assertEqual(map_keywords(conf, ["999", "413"]), ["ALB"])

    def test_empty_map_strict(self):
        conf = {"keyword_map": {}, "keep_unmapped_keywords": False}
        self.assertEqual(map_keywords(conf, ["413"]), [])

    def test_no_duplicates(self):
        conf = {"keyword_map": {"413": "ALB", "ALBU": "ALB"}}
        self.assertEqual(map_keywords(conf, ["413", "ALBU"]), ["ALB"])


class GetValueAtTest(unittest.TestCase):

    def test_values(self):
        record = "H|\\^&|||SENAITE^Roche^c111"
        self.assertEqual(get_value_at(record, [4, 1]), "Roche")
        self.assertEqual(get_value_at(record, 4), "SENAITE")

    def test_missing_component_is_empty(self):
        self.assertEqual(get_value_at("H|\\^&|||ABX|||", [4, 1]), "")

    def test_padding_removed(self):
        self.assertEqual(get_value_at("O|1||^^          27^M", [3, 2]), "27")

    def test_missing_field_is_empty(self):
        self.assertEqual(get_value_at("R|2|^^^X|1.0|||", 8), "")


class SplitMessageTest(unittest.TestCase):

    def test_comments_keep_order(self):
        # Sysmex XN : H P C O C R R L -> un seul echantillon, O conserve
        msg = "\r".join(["H|\\^&|||XN-550", "P|1", "C|1||note", "O|1||^^27",
                          "C|1||note", "R|1|^^^^WBC|8.1", "R|2|^^^^RBC|2.6", "L|1|N"])
        parts = split_message(msg)
        self.assertEqual(len(parts), 1)
        self.assertEqual([r[0] for r in parts[0].split("\n")],
                         ["H", "P", "C", "O", "C", "R", "R", "L"])

    def test_two_orders(self):
        msg = "\r".join(["H|\\^&|||X", "P|1", "O|1|S1", "R|1|^^^A|1",
                          "O|2|S2", "R|1|^^^A|2", "L|1|N"])
        parts = split_message(msg)
        self.assertEqual(len(parts), 2)
        self.assertTrue("O|2|S2" in parts[1] and "O|1|S1" not in parts[1])
        self.assertTrue(parts[1].startswith("H|") and "P|1" in parts[1])

    def test_no_header(self):
        self.assertEqual(split_message("P|1\rR|1|"), [])


class DetectionLimitTest(unittest.TestCase):
    """"< 1.20" doit arriver entier a setResult, avec la limite manuelle permise."""

    def make_api(self):
        calls = {}

        class Analysis(object):
            def setAllowManualDetectionLimit(self, value):
                calls["allow_manual"] = value

        class Api(object):
            @staticmethod
            def stringify(value):
                return str(value) if value is not None else ""

            @staticmethod
            def search_analysis(ids, keywords):
                return Analysis()

            @staticmethod
            def import_result(data):
                # l'original de senaite.lis2a retire le "<" si is_detection_limit
                result = data["result"]
                if Api.is_detection_limit(result):
                    result = result[1:].strip()
                calls["result"] = result
                return True

            @staticmethod
            def is_detection_limit(result):
                return result[:1] in ("<", ">")

        wrap_import_result(Api)
        return Api, calls

    def test_operand_kept(self):
        api, calls = self.make_api()
        api.import_result({"id": ["SID13"], "keyword": ["BHCG"], "result": "< 1.20"})
        self.assertEqual(calls, {"allow_manual": True, "result": "< 1.20"})

    def test_plain_result_untouched(self):
        api, calls = self.make_api()
        api.import_result({"id": ["S1"], "keyword": ["WBC"], "result": "7.15"})
        self.assertEqual(calls, {"result": "7.15"})


if __name__ == "__main__":
    unittest.main()
