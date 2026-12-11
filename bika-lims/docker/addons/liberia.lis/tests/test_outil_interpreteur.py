# -*- coding: utf-8 -*-
"""Tests de outils/interpreteur.py (sans Plone).
Lancer : python3 tests/test_outil_interpreteur.py"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "outils"))

import interpreteur as tool  # noqa: E402
import lis2a_hors_ligne as astm  # noqa: E402

DATA = os.path.join(HERE, "data")
C111 = os.path.join(DATA, "cobas_c111_trames.txt")
SYSMEX = os.path.join(DATA, "sysmex_xn550.txt")
PENTRA = os.path.join(DATA, "pentra_xlr.txt")
GENEXPERT = os.path.join(DATA, "genexpert.txt")
HEMOSCREEN = os.path.join(DATA, "hemoscreen_fresh_blood.hl7")
DCA = os.path.join(DATA, "dca_vantage.txt")
# Messages construits d'apres la documentation des fabricants (pas des captures)
DXH = os.path.join(DATA, "beckman_dxh520_doc.txt")
DXH_QC = os.path.join(DATA, "beckman_dxh520_qc_doc.txt")
XQ320 = os.path.join(DATA, "sysmex_xq320_doc.txt")


def run(*argv):
    lines = []
    code = tool.main(list(argv), out=lines.append)
    return code, "\n".join(lines)


class ReadTest(unittest.TestCase):

    def test_raw_frames_decoded(self):
        protocol, message = tool.read_message(C111)
        self.assertEqual(protocol, "astm")
        records = astm.get_raw_records(message)
        self.assertEqual([r[0] for r in records], list("HPORCML"))
        self.assertTrue(records[3].startswith("R|1|^^^413|40.13|"))

    def test_hl7(self):
        self.assertEqual(tool.read_message(HEMOSCREEN)[0], "hl7")

    def test_unknown_protocol(self):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        tmp.write("\x0224/10/29 13:08 ID# 1DC042FP Na 131 mmol/L")
        tmp.close()
        self.assertRaises(SystemExit, tool.read_message, tmp.name)
        os.unlink(tmp.name)


class InspectTest(unittest.TestCase):

    def test_astm_positions(self):
        code, text = run("inspecter", C111)
        self.assertEqual(code, 0)
        self.assertIn("H.[4, 2] = 'c111'", text)
        self.assertIn("R.[3, 0] = '40.13'   (R.Measurement)", text)

    def test_hl7_paths(self):
        code, text = run("inspecter", HEMOSCREEN)
        self.assertIn("MSH-3.1 = 'HemoScreen'", text)
        self.assertIn("OBX-3.1 = 'WBC'", text)


class GenerateAndTestTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def generate(self, message, interp_id, *extra):
        path = os.path.join(self.tmp, interp_id + ".json")
        code, text = run("generer", message, "--id", interp_id, "-o", path, *extra)
        self.assertEqual(code, 0)
        with open(path) as f:
            return path, json.load(f), text

    def test_sysmex_draft(self):
        path, conf, _ = self.generate(SYSMEX, "Sysmex_XN550")
        self.assertEqual(conf["selection_criteria"], {"H.SenderName": "XN-550"})
        self.assertEqual(conf["R"]["TestCode"], [2, 4])
        # ID dans O.3 composant 2 (^^   27^M)
        self.assertEqual(conf["mappings"]["id"], ["O.SpecimenID_3_2"])
        self.assertEqual(conf["O"]["SpecimenID_3_2"], [3, 2])
        # codes du catalogue associes, les autres a completer
        self.assertEqual(conf["keyword_map"]["WBC"], "WBC")
        self.assertEqual(conf["keyword_map"]["HCT"], "HCT")
        # code usuel associe a son mot-cle standard (reference/instrument_codes.json)
        self.assertEqual(conf["keyword_map"]["NEUT%"], "NEUT_PCT")
        # alarmes de l'automate : a traiter a la main
        self.assertIn("Anemia", conf["_codes_a_associer"])
        self.assertFalse(conf["keep_unmapped_keywords"])

        code, text = run("tester", SYSMEX, "--interprete", path)
        self.assertEqual(code, 0)
        self.assertIn("Interprete choisi : Sysmex_XN550", text)
        self.assertIn("=> 23 resultat(s) seraient envoyes a Bika.", text)
        # ID sans les espaces de bourrage du Sysmex ("      27")
        self.assertIn("  27                   WBC            WBC          8.13", text)
        self.assertIn("Codes ignores (absents de keyword_map) : Eosinophilia, Anemia", text)

    def test_unmapped_code_ignored(self):
        path, conf, _ = self.generate(C111, "Roche_c111")
        self.assertEqual(conf["selection_criteria"], {
            "H.SenderName": "SENAITE", "H.SenderName_1": "Roche", "H.SenderName_2": "c111"})
        self.assertEqual(conf["_codes_a_associer"], {"413": ""})
        code, text = run("tester", C111, "--interprete", path)
        self.assertIn("Codes ignores (absents de keyword_map) : 413", text)
        self.assertIn("=> 0 resultat(s)", text)

        conf["keyword_map"] = {"413": "ALB"}
        with open(path, "w") as f:
            json.dump(conf, f)
        code, text = run("tester", C111, "--interprete", path)
        self.assertEqual(code, 0)
        self.assertIn("413            ALB          40.13", text)

    def test_hl7_draft(self):
        path, conf, _ = self.generate(HEMOSCREEN, "PixCell_HemoScreen")
        self.assertEqual(conf["selection_criteria"],
                         {"MSH-3.1": "HemoScreen", "MSH-4.1": "PixCell"})
        self.assertIn("PID-2.1", conf["sample_id"])
        code, text = run("tester", HEMOSCREEN, "--interprete", path)
        self.assertEqual(code, 0)
        self.assertIn("=> 20 resultat(s)", text)

    def test_code_position_forced(self):
        _, conf, _ = self.generate(GENEXPERT, "Cepheid_GeneXpert", "--code", "2,1")
        self.assertEqual(conf["R"]["TestCode"], [2, 1])
        self.assertIn("MTB-RIF", conf["_codes_a_associer"])


class RegressionTest(unittest.TestCase):
    """Les interpretes du depot ne doivent pas bloquer les autres automates."""

    def test_c111_does_not_break_pentra(self):
        # H.4 du Pentra = "ABX" : l'interprete c111 lit H.4 composant 1, absent.
        code, text = run("tester", PENTRA)
        self.assertNotIn("ECHEC : Bika rejetterait", text)
        self.assertIn("Interprete choisi : Horiba_Pentra", text)

    def test_repo_interpreters_on_own_messages(self):
        code, text = run("tester", C111)
        self.assertIn("Interprete choisi : RocheCobasC111", text)
        code, text = run("tester", SYSMEX)
        self.assertEqual(code, 0)
        self.assertIn("Interprete choisi : Sysmex", text)
        self.assertIn("  27                   NEUT%          NEUT_PCT     57.4", text)
        self.assertIn("=> 23 resultat(s)", text)
        # GeneXpert : seuls les resultats finaux (statut F) MTB et RIF, pas les sondes
        code, text = run("tester", GENEXPERT)
        self.assertIn("Interprete choisi : Cepheid_GeneXpert", text)
        self.assertIn("PR25A137             MTB            MTB          NOT DETECTED", text)
        self.assertIn("=> 2 resultat(s)", text)
        # DCA Vantage : ID en P.2, codes Alb/Crt/Ratio -> MALB/UCREA/ACR
        code, text = run("tester", DCA)
        self.assertEqual(code, 0)
        self.assertIn("Interprete choisi : Siemens_DCAVantage", text)
        self.assertIn("BU24R554             Alb            MALB         63.7", text)
        self.assertIn("=> 3 resultat(s)", text)
        # Beckman DxH 500 (separateur de composant "!", date en R.13)
        code, text = run("tester", DXH)
        self.assertIn("Interprete choisi : Beckman_DxH500", text)
        self.assertIn("JFK-DXH-01           WBC            WBC          7.15           20261211092900", text)
        self.assertIn("JFK-DXH-01           LY             LYMPH_PCT    28.40", text)
        self.assertIn("=> 6 resultat(s)", text)
        # controle qualite DxH (H.ProcessingID = Q) : pas importe
        code, text = run("tester", DXH_QC)
        self.assertIn("aucun interprete ne reconnait", text)
        # Sysmex XQ-320 : meme format que les autres Sysmex
        code, text = run("tester", XQ320)
        self.assertIn("Interprete choisi : Sysmex ", text)
        self.assertIn("JFK-XQ-01            WBC            WBC          6.4", text)
        code, text = run("tester", HEMOSCREEN)
        self.assertIn("Interprete choisi : PixCell_HemoScreen", text)


# message -> interprete attendu (None : aucun interprete ne doit le prendre)
ATTENDUS = [
    ("cobas_c111_trames.txt", "RocheCobasC111", 1),
    ("sysmex_xn550.txt", "Sysmex", 23),
    ("sysmex_xn1000.txt", "Sysmex", 28),
    ("sysmex_xp100.txt", "Sysmex", 20),
    ("sysmex_xq320_doc.txt", "Sysmex", 5),
    ("beckman_dxh520_doc.txt", "Beckman_DxH500", 6),
    ("beckman_dxh520_qc_doc.txt", None, 0),
    ("pentra_xlr.txt", "Horiba_Pentra", 19),
    ("yumizen_h500.txt", None, 0),             # controle qualite
    ("yumizen_h500_patient.txt", "Horiba_Yumizen", 21),
    ("cobas_c311.txt", "Roche_Cobas_c311", 0),  # ACN pas encore associes
    ("hitachi_7600.txt", "Roche_Cobas_c311", 3),  # Na, K, Cl
    ("abbott_afinion2.txt", "Abbott_Afinion2", 1),
    ("abbott_architect.txt", "Abbott_Architect", 1),  # resultat F seul
    ("dca_vantage.txt", "Siemens_DCAVantage", 3),
    ("genexpert.txt", "Cepheid_GeneXpert", 2),
]


class AllInstrumentsTest(unittest.TestCase):
    """Chaque message est lu par son interprete, et par aucun autre."""

    def test_each_message_goes_to_its_interpreter(self):
        for name, interp, count in ATTENDUS:
            code, text = run("tester", os.path.join(DATA, name))
            if interp is None:
                self.assertIn("aucun interprete ne reconnait", text, name)
                continue
            self.assertIn("Interprete choisi : %s  [" % interp, text, name)
            self.assertIn("=> %d resultat(s)" % count, text, name)


if __name__ == "__main__":
    unittest.main()
