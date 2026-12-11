#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Creer un interprete d'automate a partir d'un message capture.

  python3 outils/interpreteur.py inspecter MESSAGE
  python3 outils/interpreteur.py generer   MESSAGE --id Fabricant_Modele [-o fichier.json]
  python3 outils/interpreteur.py tester    MESSAGE [--interprete fichier.json ...]

MESSAGE : un fichier capture par la passerelle (/data/messages/astm ou /hl7),
en trames ASTM brutes, en texte LIS2-A2 ou en HL7 v2. Aucun acces a Bika :
la lecture est identique a celle de Bika (liberia_lis.hl7 pour l'HL7,
outils/lis2a_hors_ligne.py pour l'ASTM). Voir outils/LISEZMOI.txt.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src", "liberia_lis")
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

import lis2a_hors_ligne as astm  # noqa: E402
from liberia_lis import hl7  # noqa: E402

SRC = os.path.normpath(SRC)
ASTM_DIR = os.path.join(SRC, "interpreters")
HL7_DIR = os.path.join(SRC, "hl7_interpreters")
CATALOG = os.path.normpath(os.path.join(SRC, "..", "..", "reference", "analyses.json"))
ALIASES = os.path.normpath(os.path.join(SRC, "..", "..", "reference", "instrument_codes.json"))

# Noms LIS2-A2 des positions (champ, composant) pour l'affichage
NAMES = {}
for _rt in "HPOR":
    for _name, _pos in astm.BASE[_rt].items():
        _pos = (_pos, 0) if isinstance(_pos, int) else tuple(_pos)
        NAMES.setdefault((_rt,) + _pos, _name)

HL7_NAMES = {
    "MSH-3": "application emettrice (souvent le modele)",
    "MSH-4": "etablissement emetteur (souvent le fabricant)",
    "MSH-7": "date du message", "MSH-9": "type de message",
    "PID-2": "ID patient", "PID-3": "ID patient", "PID-5": "nom du patient",
    "OBR-2": "n. de demande (placer)", "OBR-3": "n. de demande (filler)",
    "OBR-4": "analyse demandee", "OBR-7": "date du prelevement",
    "SPM-2": "ID du specimen",
    "OBX-2": "type de valeur", "OBX-3": "code du test", "OBX-5": "resultat",
    "OBX-6": "unite", "OBX-7": "valeurs de reference", "OBX-8": "drapeau",
    "OBX-11": "statut du resultat", "OBX-14": "date du resultat",
}

VERSION_RE = re.compile(r"^[vV]?\d+([.\-]\d+)*[a-z]?$")


# --- Lecture du fichier -------------------------------------------------------

def read_message(path):
    """Renvoie (protocole, texte) ; protocole = "astm" ou "hl7"."""
    with open(path, "rb") as f:
        text = f.read().decode("latin-1")
    stripped = text.strip()
    if stripped.startswith("{"):
        data = json.loads(stripped)
        metadata = data.get("metadata") or {}
        if metadata.get("hl7"):
            return "hl7", hl7.extract_hl7_text(stripped)
        raise SystemExit("Enveloppe JSON non geree : donner le fichier capture brut.")
    if hl7.extract_hl7_text(stripped).startswith("MSH"):
        return "hl7", hl7.extract_hl7_text(stripped)
    message = astm.decode_frames(text)
    if astm.is_compliant(message):
        return "astm", message
    raise SystemExit(
        "{} : ni ASTM LIS2-A2 (pas d'en-tete H valide) ni HL7 (pas de MSH).\n"
        "Cet automate parle sans doute un protocole proprietaire : il faudra "
        "un convertisseur, pas un interprete.".format(path))


def catalog_keywords(path=CATALOG):
    if not os.path.exists(path):
        return set()
    with open(path) as f:
        return set(s["keyword"] for s in json.load(f).get("services", []))


# --- inspecter ----------------------------------------------------------------

def inspect_astm(message, out):
    header = astm.get_header(message)
    fsep, rsep, csep = header[1], header[2], header[3]
    out("Protocole : ASTM LIS2-A2. Separateurs : champ {!r}, repetition {!r}, "
        "composant {!r}".format(fsep, rsep, csep))
    parts = astm.split_message(message)
    out("Echantillons dans le message : {}".format(len(parts)))
    out("Positions au format des interpretes : [champ, composant], comptes a partir de 0.\n")
    for record in astm.get_raw_records(message):
        rt = record[0]
        out(record)
        fields = record.split(fsep)
        for i, field in enumerate(fields):
            if i == 0 or (rt == "H" and i == 1) or not field.strip():
                continue
            comps = field.split(csep)
            for j, comp in enumerate(comps):
                if not comp.strip():
                    continue
                name = NAMES.get((rt, i, j)) or (NAMES.get((rt, i, 0)) if len(comps) == 1 else None)
                out("   {}.[{}, {}] = {!r}{}".format(
                    rt, i, j, comp, "   ({}.{})".format(rt, name) if name else ""))
        out("")


def inspect_hl7(text, out):
    segments, csep = hl7.parse_segments(text)
    out("Protocole : HL7 v2. Chemins au format SEGMENT-champ.composant (comptes a partir de 1).\n")
    for seg in segments:
        out("|".join(["MSH"] + seg[2:]) if seg[0] == "MSH" else "|".join(seg))
        for i, field in enumerate(seg):
            if i == 0 or (seg[0] == "MSH" and i in (1, 2)) or not field.strip():
                continue
            comps = field.split(csep)
            label = HL7_NAMES.get("{}-{}".format(seg[0], i), "")
            for j, comp in enumerate(comps, 1):
                if comp.strip():
                    out("   {}-{}.{} = {!r}{}".format(
                        seg[0], i, j, comp, "   ({})".format(label) if label else ""))
        out("")


# --- generer ------------------------------------------------------------------

def looks_like_model(value):
    """Un composant qui designe le modele : des lettres, pas une version, pas
    un numero de serie, pas un nom d'etablissement (espaces)."""
    v = value.strip()
    return (bool(v) and re.search(r"[A-Za-z]", v) and not VERSION_RE.match(v)
            and " " not in v and len(v) <= 24
            # numero de serie : 5 chiffres ou plus (ex. BD634545)
            and sum(c.isdigit() for c in v) < min(5, len(v) * 0.8))


def standard_codes(path=ALIASES):
    """Codes usuels des automates (NEUT%, LYM#...) -> mot-cle standard du catalogue."""
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f).get("codes", {})


def split_map(codes, known, aliases=None):
    aliases = standard_codes() if aliases is None else aliases
    keyword_map, todo = {}, {}
    for c in codes:
        if c in known:
            keyword_map[c] = c
        elif aliases.get(c) in known:
            keyword_map[c] = aliases[c]
        else:
            todo[c] = ""
    return keyword_map, todo


def generate_astm(message, interp_id, known, code_path=None):
    notes = []
    header = astm.get_header(message)
    fsep, csep = header[1], header[3]
    hfields = header.split(fsep)
    sender = hfields[4].split(csep) if len(hfields) > 4 else []
    criteria, positions_h = {}, {}
    picked = [j for j, c in enumerate(sender) if looks_like_model(c)]
    if not picked and sender and sender[0].strip():
        picked = [0]
    for j in picked[:3]:
        name = "SenderName" if j == 0 else "SenderName_{}".format(j)
        if j:
            positions_h[name] = [4, j]
        criteria["H." + name] = sender[j].strip()
    if not criteria:
        notes.append("En-tete H sans nom d'expediteur (champ 4) : criteres a ecrire a la main.")

    # ID d'echantillon : composants non vides des champs O.2 et O.3
    ids, positions_o = [], {}
    for record in astm.get_records(message, "O"):
        ofields = record.split(fsep)
        for i in (2, 3):
            comps = ofields[i].split(csep) if len(ofields) > i else []
            for j, comp in enumerate(comps):
                value = comp.strip()
                if not value or any(value == v for _, v in ids):
                    continue
                name = ({(2, 0): "SpecimenID", (3, 0): "InstrumentSpecimenID"}.get((i, j))
                        or "SpecimenID_{}_{}".format(i, j))
                if not any(n == name for n, _ in ids):
                    ids.append((name, value))
                    if j:
                        positions_o[name] = [i, j]
    # un seul caractere (position, drapeau) : seulement s'il n'y a rien d'autre
    ids = [nv for nv in ids if len(nv[1]) > 1] or ids
    ids.sort(key=lambda nv: -len(nv[1]))
    positions_o = dict((n, p) for n, p in positions_o.items() if any(n == x for x, _ in ids))
    if not ids:
        notes.append("Aucun ID d'echantillon trouve dans O.2 / O.3 : a ecrire a la main.")
    elif len(ids) > 1:
        notes.append("Plusieurs ID possibles : {}. Gardez dans mappings.id celui qui porte "
                     "le code-barres Bika : un compteur ou un numero de position pourrait "
                     "correspondre par erreur a l'ID client d'un autre echantillon.".format(
                         ", ".join("O.{} = {!r}".format(n, v) for n, v in ids)))

    records = astm.get_records(message, "R")
    if not records:
        notes.append("Aucun enregistrement R (resultat) dans ce message.")
    split = [r.split(fsep) for r in records]

    # Code du test : le composant du champ R.2 qui varie le plus
    positions_r = {}
    if code_path:
        field, comp = [int(x) for x in code_path]
        code_pos = [field, comp]
    else:
        best, code_pos = -1, [2, 3]
        for j in sorted(range(8), key=lambda k: (k != 3, k != 0, k)):
            values = set()
            for f in split:
                comps = f[2].split(csep) if len(f) > 2 else []
                if j < len(comps) and comps[j].strip():
                    values.add(comps[j].strip())
            if len(values) > best:
                best, code_pos = len(values), [2, j]
        varying = [j for j in range(8) if len(set(
            (f[2].split(csep) + [""] * 8)[j] for f in split if len(f) > 2)) > 1]
        if len(varying) > 1:
            notes.append("Plusieurs composants de R.2 changent d'un resultat a l'autre "
                         "({}) : verifiez le code choisi, ou forcez-le avec "
                         "--code 2,<composant>.".format(", ".join("[2, %d]" % j for j in varying)))
    positions_r["TestCode"] = code_pos

    codes = []
    for f in split:
        comps = f[code_pos[0]].split(csep) if len(f) > code_pos[0] else []
        if code_pos[1] < len(comps) and comps[code_pos[1]].strip() and comps[code_pos[1]] not in codes:
            codes.append(comps[code_pos[1]])

    statuses = sorted(set(f[8].strip() if len(f) > 8 else "" for f in split))
    result_criteria = {"R.ResultStatus": statuses or ["F", "C"]}
    if [x for x in statuses if x not in ("F", "C")]:
        notes.append("Statuts de resultat vus (R.8) : {}. Retirez de result_criteria ceux "
                     "qui ne sont pas des resultats definitifs (\"\" = statut vide).".format(
                         ", ".join(repr(x) for x in statuses)))

    completed = any(len(f) > 12 and f[12].strip() for f in split)
    keyword_map, todo = split_map(codes, known)

    conf = {
        "id": interp_id,
        "extends": "LIS2-A2",
        "selection_criteria": criteria,
        "result_criteria": result_criteria,
        "mappings": {
            "id": ["O." + n for n, _ in ids] or ["O.SpecimenID", "O.InstrumentSpecimenID"],
            "keyword": ["R.TestCode"],
            "result": "R.Measurement",
            "capture_date": "R.DateTimeCompleted" if completed else "R.DateTimeStarted",
        },
        "keyword_map": keyword_map,
        "keep_unmapped_keywords": False,
        "_codes_a_associer": todo,
        "H": positions_h,
        "O": positions_o,
        "R": positions_r,
    }
    for key in ("H", "O"):
        if not conf[key]:
            del conf[key]
    return conf, notes


def generate_hl7(text, interp_id, known, code_path=None):
    notes = []
    segments, csep = hl7.parse_segments(text)
    msh = segments[0]
    criteria = {}
    for path in ("MSH-3.1", "MSH-4.1"):
        value = hl7.get_value(msh, path, csep)
        if value:
            criteria[path] = value
    if not criteria:
        notes.append("MSH-3 et MSH-4 vides : criteres de selection a ecrire a la main.")

    found = []
    for seg in segments:
        for path in ("PID-2.1", "PID-3.1", "OBR-3.1", "OBR-2.1", "SPM-2.1"):
            if seg[0] == path[:3] and hl7.get_value(seg, path, csep) and path not in found:
                found.append(path)
    order = ["OBR-3.1", "OBR-2.1", "SPM-2.1", "PID-3.1", "PID-2.1"]
    sample_id = [p for p in order if p in found] or list(hl7.DEFAULTS["sample_id"])
    if any(p.startswith("PID") for p in sample_id):
        notes.append("L'ID d'echantillon est cherche aussi dans PID (ID patient) : sur cet "
                     "automate, verifiez quel champ porte le code-barres Bika.")

    keyword = code_path or "OBX-3.1"
    codes = []
    for seg in segments:
        if seg[0] == "OBX":
            code = hl7.get_value(seg, keyword, csep)
            if code and code not in codes:
                codes.append(code)
    keyword_map, todo = split_map(codes, known)
    conf = {
        "id": interp_id,
        "selection_criteria": criteria,
        "sample_id": sample_id,
        "keyword": keyword,
        "keyword_map": keyword_map,
        "keep_unmapped_keywords": False,
        "_codes_a_associer": todo,
        "result": "OBX-5.1",
        "status": "OBX-11",
        "accepted_status": ["F", "C"],
        "capture_date": "OBX-14",
    }
    return conf, notes


# --- tester -------------------------------------------------------------------

def test_astm(message, paths, out):
    problems = 0
    try:
        parts = astm.extract(message, astm.load_interpreters(paths))
    except ValueError as e:
        out("ECHEC : Bika rejetterait tout le message.\n  {}".format(e))
        return 1
    total = 0
    for part, interp, results in parts:
        if not astm.get_records(part, "R"):
            out("(fragment sans resultat : senaite.lis2a decoupe le message a chaque C ou M "
                "repete ; sans effet)")
            continue
        if interp is None:
            out("ECHEC : aucun interprete ne reconnait ce message.")
            problems += 1
            continue
        source = interp.source
        if source and os.path.isfile(source) and not os.path.relpath(source).startswith(".."):
            source = os.path.relpath(source)
        out("Interprete choisi : {}  [{}]".format(interp.id, source))
        if interp.source and interp.source.startswith("(LIS2-A2"):
            out("  Attention : c'est l'interprete generique. Ajoutez un interprete pour ce modele.")
        problems += show(results, out, astm_style=True)
        total += len([r for r in results if not r.get("ignored")])
    if len(parts) > 1:
        out("Total : {} resultat(s) sur {} fragment(s).".format(total, len(parts)))
    return problems


def test_hl7(text, paths, out):
    interpreters = []
    for path in paths:
        with open(path) as f:
            conf = dict(hl7.DEFAULTS)
            conf.update(json.load(f))
            conf.setdefault("id", os.path.basename(path)[:-5])
            interpreters.append(conf)
    try:
        interp_id, results = hl7.extract_results(text, interpreters)
    except ValueError as e:
        out("ECHEC : {}".format(e))
        return 1
    out("Interprete choisi : {}".format(interp_id))
    return show(results, out, astm_style=False)


def show(results, out, astm_style):
    known = catalog_keywords()
    imported = [r for r in results if not r.get("ignored")]
    if not results:
        out("  Aucun resultat retenu (verifiez result_criteria / accepted_status).")
        return 1 if astm_style is False else 0
    out("  {:<20} {:<14} {:<12} {:<14} {}".format(
        "ID echantillon", "code" if astm_style else "", "mot-cle Bika", "resultat", "date"))
    problems = 0
    ignored = [r for r in results if r.get("ignored") == "code non associe a un mot-cle Bika"]
    for r in results:
        if r in ignored:
            continue
        code = (",".join(r.get("codes") or []) or "-") if astm_style else ""
        keyword = ",".join(r.get("keyword") or []) or "-"
        line = "  {:<20} {:<14} {:<12} {:<14} {}".format(
            " / ".join(r["id"]) or "-", code, keyword, str(r.get("result")),
            r.get("capture_date") or "-")
        if r.get("ignored"):
            line += "   IGNORE : " + r["ignored"]
        elif known and not set(r["keyword"]) & known:
            line += "   ? mot-cle absent du catalogue"
            problems += 1
        out(line)
    if ignored:
        out("  Codes ignores (absents de keyword_map) : {}".format(
            ", ".join(",".join(r.get("codes") or []) for r in ignored)))
    out("  => {} resultat(s) seraient envoyes a Bika.".format(len(imported)))
    out("  Rappel : Bika n'importe que si l'echantillon existe, est recu, et que "
        "l'analyse n'est pas encore soumise.")
    return problems


# --- Ligne de commande --------------------------------------------------------

def main(argv=None, out=print):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("inspecter", help="afficher chaque champ et sa position")
    p.add_argument("message")
    p = sub.add_parser("generer", help="produire un brouillon d'interprete")
    p.add_argument("message")
    p.add_argument("--id", required=True, help="ex. Sysmex_XN550")
    p.add_argument("--code", help="position du code du test : ASTM 2,3 ; HL7 OBX-3.1")
    p.add_argument("-o", "--sortie", help="fichier .json a ecrire")
    p = sub.add_parser("tester", help="montrer ce que Bika importerait")
    p.add_argument("message")
    p.add_argument("--interprete", action="append",
                   help="fichier .json a tester (repetable). Defaut : tous les "
                        "interpretes du depot, comme dans Bika")
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help()
        return 2

    protocol, message = read_message(args.message)

    if args.cmd == "inspecter":
        (inspect_astm if protocol == "astm" else inspect_hl7)(message, out)
        return 0

    if args.cmd == "generer":
        known = catalog_keywords()
        if protocol == "astm":
            code = args.code.split(",") if args.code else None
            conf, notes = generate_astm(message, args.id, known, code)
        else:
            conf, notes = generate_hl7(message, args.id, known, args.code)
        text = json.dumps(conf, indent=2, ensure_ascii=False) + "\n"
        if args.sortie:
            with open(args.sortie, "w") as f:
                f.write(text)
            out("Brouillon ecrit : {}".format(args.sortie))
        else:
            out(text)
        out("A faire avant de deployer :")
        if conf["_codes_a_associer"]:
            out("- Associer a un mot-cle Bika les codes de _codes_a_associer (deplacez-les "
                "dans keyword_map), puis supprimer _codes_a_associer.")
        out("- Verifier que selection_criteria est identique sur tous les automates de ce "
            "modele (pas de numero de serie, pas de nom de site).")
        for note in notes:
            out("- " + note)
        dest = ASTM_DIR if protocol == "astm" else HL7_DIR
        out("- Tester : python3 outils/interpreteur.py tester {} --interprete <brouillon>".format(
            args.message))
        out("- Deployer : copier le fichier dans {}".format(os.path.relpath(dest)))
        return 0

    paths = args.interprete or sorted(glob.glob(os.path.join(
        ASTM_DIR if protocol == "astm" else HL7_DIR, "*.json")))
    problems = (test_astm if protocol == "astm" else test_hl7)(message, paths, out)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
