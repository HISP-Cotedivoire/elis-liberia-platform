# -*- coding: utf-8 -*-
"""Tests de la lecture HL7 (sans Plone). Lancer : python3 tests/test_hl7_parser.py"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from liberia_lis.hl7 import DEFAULTS  # noqa: E402
from liberia_lis.hl7 import extract_results  # noqa: E402


def interpreter(**config):
    data = dict(DEFAULTS)
    data.update(config)
    return data


MINDRAY = interpreter(id="Mindray", selection_criteria={"MSH-3.1": "BC-5380"},
                      keyword_map={"HGB": "Hemoglobine"})

MESSAGE = "\r".join([
    "MSH|^~\\&|BC-5380|Mindray|||20261210112000||ORU^R01|7|P|2.3.1",
    "PID|||P1",
    "OBR|1||S-0042",
    "OBX|1|NM|WBC||6.1|10*9/L|||||F|||20261210111900",
    "OBX|2|NM|HGB||12.9|g/dL|||||F|||20261210111900",
    "OBX|3|NM|PLT||250|10*9/L|||||P|||20261210111900",
    "OBR|2||",
    "OBX|1|NM|RBC||4.5||||||F",
    "SPM|1|S-0043",
])


class TestHL7(unittest.TestCase):

    def test_results(self):
        interp_id, results = extract_results(MESSAGE, [MINDRAY])
        self.assertEqual(interp_id, "Mindray")
        self.assertEqual(len(results), 3)  # PLT au statut P est ignore
        self.assertEqual(results[0], {
            "id": ["S-0042"], "keyword": ["WBC"], "result": "6.1",
            "capture_date": "2026/12/10 11:19:00"})
        self.assertEqual(results[1]["keyword"], ["Hemoglobine"])
        self.assertEqual(results[2]["id"], ["S-0043"])  # ID lu dans SPM-2

    def test_json_envelope_and_mllp(self):
        envelope = json.dumps({"metadata": {"hl7": "\x0b" + MESSAGE + "\x1c\r"}})
        self.assertEqual(len(extract_results(envelope, [MINDRAY])[1]), 3)

    def test_unknown_sender(self):
        other = interpreter(id="X", selection_criteria={"MSH-3.1": "AUTRE"})
        self.assertRaises(ValueError, extract_results, MESSAGE, [other])

    def test_unmapped_keywords_dropped(self):
        strict = interpreter(id="S", selection_criteria={"MSH-3.1": "BC-5380"},
                             keyword_map={"WBC": "WBC"},
                             keep_unmapped_keywords=False)
        results = extract_results(MESSAGE, [strict])[1]
        self.assertEqual([r["keyword"] for r in results], [["WBC"]])

    def test_hemoscreen_interpreter(self):
        # Interprète livré : l'ID d'échantillon du HemoScreen est en PID-2
        hemoscreen = "\r".join([
            "MSH|^~\\&|HemoScreen|PixCell|||20231224174110||ORU^R01|0|P|2.4",
            "PID||35",
            "OBR||||OBS|||20231210111800",
            "OBX|0|NM|WBC||11.7|10*3/uL|||||F|||20231210111800|0000000-0001-HS",
            "OBX|2|NM|HGB||14.25|g/dL|||||F|||20231210111800|0000000-0001-HS",
            "OBX|3|NM|HCT||34.44|%|||||F|||20231210111800|0000000-0001-HS",
        ])
        interp_id, results = extract_results(hemoscreen)
        self.assertEqual(interp_id, "PixCell_HemoScreen")
        self.assertEqual([(r["id"], r["keyword"], r["result"]) for r in results],
                         [(["35"], ["WBC"], "11.7"), (["35"], ["HGB"], "14.25"),
                          (["35"], ["HCT"], "34.44")])

    def test_hemoscreen_quality_control_ignored(self):
        # OBR-4 = LQC (controle qualite) ou PRF (aptitude) : rien n'est importe
        for kind in ("LQC", "PRF"):
            qc = "\r".join([
                "MSH|^~\\&|HemoScreen|PixCell|||20231224173346||ORU^R01|1|P|2.4",
                "PID||PIX240205N",
                "OBR||||%s|||20231210114100" % kind,
                "OBX|0|NM|WBC||7.1|10*3/uL|||||F|||20231210114100|x",
            ])
            self.assertEqual(extract_results(qc)[1], [], kind)


if __name__ == "__main__":
    unittest.main()
