# -*- coding: utf-8 -*-
"""Lecture des messages HL7 v2 (ORU^R01) envoyés par senaite-hl7-server.

Ce module ne dépend pas de Plone : il transforme un message HL7 brut en une
liste de résultats au format attendu par senaite.lis2a.api.analysis.import_result
({"id": [...], "keyword": [...], "result": "...", "capture_date": DateTime}).
Compatible Python 2.7 (Bika LIMS / Plone 5.2) et Python 3 (tests).
"""

import json
import os
import re

try:
    string_types = (basestring,)  # noqa: F821 (Python 2)
except NameError:
    string_types = (str,)

# Dossier des interprètes HL7 (un fichier .json par modèle d'automate)
INTERPRETERS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "hl7_interpreters")

# Valeurs par défaut d'un interprète
DEFAULTS = {
    "selection_criteria": {},
    # filtre par commande (groupe OBR), ex. {"OBR-4.1": ["OBS"]} : patients
    # seulement, sans les controles qualite. Valeur : liste des valeurs admises.
    "order_criteria": {},
    "sample_id": ["OBR-3.1", "OBR-2.1", "SPM-2.1"],
    "keyword": "OBX-3.1",
    "keyword_map": {},
    "keep_unmapped_keywords": True,
    "result": "OBX-5.1",
    "status": "OBX-11",
    "accepted_status": ["F", "C"],
    "capture_date": "OBX-14",
}

PATH_RE = re.compile(r"^([A-Z][A-Z0-9]{2})-(\d+)(?:\.(\d+))?$")
MLLP_CHARS = "\x0b\x1c"


# --- Lecture du message -------------------------------------------------------

def extract_hl7_text(message):
    """Renvoie le texte HL7 brut. Accepte le texte brut (format "hl7" du
    serveur) ou l'enveloppe JSON (format "json", texte dans metadata.hl7).
    """
    if not isinstance(message, string_types):
        raise ValueError("Message HL7 non textuel: {!r}".format(message))
    text = message.strip()
    if text.startswith("{"):
        data = json.loads(text)
        text = (data.get("metadata") or {}).get("hl7") or ""
    for char in MLLP_CHARS:
        text = text.replace(char, "")
    return text.strip()


def parse_segments(text):
    """Découpe le message en segments. Chaque segment est la liste de ses
    champs, numérotés comme dans la norme : seg[0] = nom, seg[n] = champ n.
    Pour MSH, seg[1] est le séparateur de champ et seg[2] les caractères
    d'encodage, comme dans la norme.
    """
    lines = [l for l in re.split(r"\r\n|\r|\n", text) if l.strip()]
    if not lines or not lines[0].startswith("MSH"):
        raise ValueError("Message HL7 invalide : pas de segment MSH")
    field_sep = lines[0][3]
    encoding = lines[0][4:8]
    comp_sep = encoding[0] if encoding else "^"
    segments = []
    for line in lines:
        parts = line.split(field_sep)
        if parts[0] == "MSH":
            parts = ["MSH", field_sep] + parts[1:]
        segments.append(parts)
    return segments, comp_sep


def get_value(segment, path, comp_sep="^"):
    """Valeur d'un champ, ex. "OBX-3.1" = champ 3, composant 1."""
    match = PATH_RE.match(path or "")
    if not match or segment is None:
        return ""
    field, comp = int(match.group(2)), match.group(3)
    if field >= len(segment):
        return ""
    value = segment[field]
    if comp:
        comps = value.split(comp_sep)
        index = int(comp) - 1
        value = comps[index] if index < len(comps) else ""
    return value.strip()


def segment_name(path):
    match = PATH_RE.match(path or "")
    return match.group(1) if match else None


# --- Interprètes --------------------------------------------------------------

def load_interpreters(directory=INTERPRETERS_DIR):
    """Charge les interprètes .json du dossier (seuls les .json sont lus)."""
    interpreters = []
    if not os.path.isdir(directory):
        return interpreters
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(directory, name), "r") as f:
            config = json.load(f)
        merged = dict(DEFAULTS)
        merged.update(config)
        merged.setdefault("id", name[:-5])
        interpreters.append(merged)
    return interpreters


def find_interpreter(segments, comp_sep, interpreters):
    """Premier interprète dont tous les critères (champs MSH) correspondent."""
    msh = segments[0]
    for interpreter in interpreters:
        criteria = interpreter.get("selection_criteria") or {}
        if not criteria:
            continue
        if all(get_value(msh, path, comp_sep) == expected
               for path, expected in criteria.items()):
            return interpreter
    return None


# --- Conversion en résultats --------------------------------------------------

def to_datetime_string(value):
    """Date HL7 (AAAAMMJJ[HHMM[SS]]) vers "AAAA/MM/JJ HH:MM:SS", ou None."""
    digits = re.sub(r"[^0-9]", "", (value or "").split("+")[0].split("-")[0])
    if len(digits) < 8:
        return None
    digits = (digits + "000000")[:14]
    return "{}/{}/{} {}:{}:{}".format(
        digits[0:4], digits[4:6], digits[6:8],
        digits[8:10], digits[10:12], digits[12:14])


def order_groups(segments):
    """Regroupe les segments par commande : un OBR et ce qui le suit.
    Le PID en cours est rattaché à chaque groupe."""
    groups, current, pid = [], None, None
    for seg in segments:
        name = seg[0]
        if name == "PID":
            pid = seg
        elif name == "OBR":
            current = {"PID": pid, "OBR": seg, "SPM": None, "OBX": []}
            groups.append(current)
        elif name == "OBX":
            if current is None:  # OBX sans OBR : groupe implicite
                current = {"PID": pid, "OBR": None, "SPM": None, "OBX": []}
                groups.append(current)
            current["OBX"].append(seg)
        elif name == "SPM" and current is not None:
            current["SPM"] = seg
    return groups


def extract_results(message, interpreters=None):
    """Renvoie (id de l'interprète, liste de résultats) pour un message HL7."""
    text = extract_hl7_text(message)
    segments, comp_sep = parse_segments(text)
    if interpreters is None:
        interpreters = load_interpreters()
    interpreter = find_interpreter(segments, comp_sep, interpreters)
    if not interpreter:
        msh = segments[0]
        raise ValueError(
            "Aucun interprete HL7 pour l expediteur MSH-3={!r}, MSH-4={!r}"
            .format(get_value(msh, "MSH-3.1", comp_sep),
                    get_value(msh, "MSH-4.1", comp_sep)))

    keyword_map = interpreter.get("keyword_map") or {}
    accepted = interpreter.get("accepted_status") or []
    results = []
    order_criteria = interpreter.get("order_criteria") or {}
    for group in order_groups(segments):
        if not all(get_value(group.get(segment_name(path)), path, comp_sep) in allowed
                   for path, allowed in order_criteria.items()):
            continue
        for obx in group["OBX"]:
            context = dict(group, OBX=obx)

            status = get_value(obx, interpreter["status"], comp_sep)
            if accepted and status not in accepted:
                continue

            code = get_value(obx, interpreter["keyword"], comp_sep)
            keyword = keyword_map.get(code)
            if not keyword and interpreter.get("keep_unmapped_keywords"):
                keyword = code
            if not keyword:
                continue

            ids = []
            for path in interpreter["sample_id"]:
                value = get_value(context.get(segment_name(path)), path,
                                  comp_sep)
                if value and value not in ids:
                    ids.append(value)

            result = get_value(obx, interpreter["result"], comp_sep)
            if not ids or result == "":
                continue

            data = {"id": ids, "keyword": [keyword], "result": result}
            date = to_datetime_string(
                get_value(obx, interpreter["capture_date"], comp_sep))
            if date:
                data["capture_date"] = date
            results.append(data)
    return interpreter["id"], results
