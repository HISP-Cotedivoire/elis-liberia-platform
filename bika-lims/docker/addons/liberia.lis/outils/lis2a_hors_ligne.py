# -*- coding: utf-8 -*-
"""Lecture ASTM LIS2-A2 hors ligne, identique a senaite.lis2a + liberia.lis.

Reproduit, sans Plone, ce que fait Bika a la reception d'un message ASTM :
decoupage des enregistrements (correctif liberia_lis.patches), decoupage par
echantillon, choix de l'interprete (selection_criteria), filtre des resultats
(result_criteria), puis extraction (mappings + keyword_map).

Comme dans Bika avec les correctifs de liberia_lis.patches, un champ absent
est lu comme vide (get_value_at tolerant). Python 3 uniquement (outil de
poste de travail).
"""
import copy
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from liberia_lis.patches import (  # noqa: E402
    get_raw_records, get_value_at, is_header_record, map_keywords, split_message)

with open(os.path.join(HERE, "lis2a2_base.json")) as _f:
    BASE = json.load(_f)  # senaite.lis2a.interpreter.lis2a2.CONFIGURATION

RECORD_TYPES = "HPORCQLSM"

# Trame ASTM E1381 : STX, numero de trame, texte, ETB ou ETX, checksum, CR LF
FRAME_RE = re.compile(r"\x02[0-7](.*?)[\x17\x03][0-9A-Fa-f]{2}\r?\n?", re.S)


def decode_frames(text):
    """Texte d'un message ASTM. Accepte les trames brutes (fichiers de
    /data/messages/astm) ou un texte deja assemble (format lis2a)."""
    if "\x02" not in text:
        return text
    frames = FRAME_RE.findall(text)
    if not frames:
        return text
    return "".join(frames)


# --- senaite.lis2a.api.message ------------------------------------------------

def get_header(message):
    records = get_raw_records(message)
    header = records and records[0] or ""
    if is_header_record(header):
        return header
    raise ValueError("Message not compliant with LIS2-A. No valid header (H)")


def is_compliant(message):
    try:
        return bool(get_header(message))
    except ValueError:
        return False


def get_records(message, record_type):
    field_delimiter = get_header(message)[1]
    prefix = record_type + field_delimiter
    return [r for r in get_raw_records(message) if r[0:2] == prefix]


def is_composite(message):
    return len(split_message(message)) > 1


# --- senaite.lis2a.interpreter.Interpreter ------------------------------------

class Interpreter(dict):

    def __init__(self, configuration, source=None):
        base = copy.deepcopy(BASE) if configuration.get("extends") else {}
        conf = copy.deepcopy(configuration)
        for key in RECORD_TYPES:
            values = base.pop(key, {})
            values.update(conf.pop(key, {}))
            base[key] = values
        base.update(conf)
        super(Interpreter, self).__init__(**base)
        self.source = source
        self.message = None

    @property
    def id(self):
        return self["id"]

    def split_key(self, key):
        tokens = key.split(".")
        if len(tokens) != 2:
            raise ValueError("No valid field key: {}".format(key))
        return tuple(tokens)

    def get_position(self, key):
        record_type, field_name = self.split_key(key)
        position = self.get(record_type, {}).get(field_name)
        if not position:
            raise ValueError("No position set for key {}".format(key))
        return position

    def read(self, message):
        self.message = message
        header = get_header(message)
        self.field_delimiter = header[1]
        self.component_delimiter = header[3]

    def get_record_value(self, key, record):
        return get_value_at(record, self.get_position(key),
                            self.field_delimiter, self.component_delimiter)

    def get_message_values(self, key):
        records = get_records(self.message, self.split_key(key)[0])
        return [v for v in (self.get_record_value(key, r) for r in records) if v]

    @staticmethod
    def match(value, expected):
        value = value or ""
        if expected is None:
            expected = ""
        if isinstance(expected, str):
            expected = [expected.strip()]
        return value.strip() in expected

    def supports(self, message):
        criteria = self.get("selection_criteria") or {}
        if not criteria:
            raise ValueError("No selection criteria set")
        if not is_compliant(message) or is_composite(message):
            return False
        self.read(message)
        supported = False
        for key, expected in criteria.items():
            values = self.get_message_values(key)
            supported = bool(values) and all(self.match(v, expected) for v in values)
            if not supported:
                break
        return supported

    def check_result_criteria(self, record):
        criteria = self.get("result_criteria") or {}
        if not criteria:
            raise ValueError("No result criteria set")
        for key, expected in criteria.items():
            if self.split_key(key)[0] != "R":
                raise ValueError("Records other than Result are not supported")
            if not self.match(self.get_record_value(key, record), expected):
                return False
        return True

    def mapped_keys(self, mapping_id):
        key = (self.get("mappings") or {}).get(mapping_id)
        if not key:
            raise ValueError("Mapping '{}' is missing".format(mapping_id))
        return [key] if isinstance(key, str) else key

    def mapped_values(self, mapping_id, record):
        values = [self.get_record_value(k, record) for k in self.mapped_keys(mapping_id)]
        return [v for v in values if v]

    def codes(self, record):
        """Codes de test lus dans l'enregistrement, avant keyword_map."""
        return self.mapped_values("keyword", record)

    def get_results_data(self):
        records = [r for r in get_records(self.message, "R")
                   if self.check_result_criteria(r)]
        sample_ids = []
        for key in self.mapped_keys("id"):
            sample_ids.extend(self.get_message_values(key))
        results = []
        for record in records:
            codes = self.codes(record)
            keywords = map_keywords(self, codes)
            values = self.mapped_values("result", record)
            dates = sorted(self.mapped_values("capture_date", record))
            data = {
                "id": sample_ids,
                "codes": codes,
                "keyword": keywords,
                "result": values[0] if values else None,
                "capture_date": dates[-1] if dates else None,
                "record": record,
            }
            if data["id"] and data["keyword"]:
                results.append(data)
            else:
                data["ignored"] = ("pas d'ID d'echantillon" if not data["id"]
                                   else "code non associe a un mot-cle Bika")
                results.append(data)
        return results


def builtin():
    return Interpreter(BASE, source="(LIS2-A2 integre a senaite.lis2a)")


def load_interpreters(paths):
    """Interpretes des fichiers .json donnes, suivis de l'interprete integre,
    dans l'ordre ou senaite.lis2a les essaie."""
    interpreters = []
    for path in paths:
        with open(path) as f:
            interpreters.append(Interpreter(json.load(f), source=path))
    interpreters.append(builtin())
    return interpreters


def find_interpreter(message, interpreters):
    """Comme senaite.lis2a.api.get_interpreter_for. Une ValueError levee par
    un interprete interrompt la recherche, comme dans Bika."""
    if is_composite(message):
        found = [find_interpreter(m, interpreters) for m in split_message(message)]
        ids = set(i.id if i else None for i in found)
        return found[0] if len(ids) == 1 else None
    for interpreter in interpreters:
        try:
            if interpreter.supports(message):
                return interpreter
        except ValueError as e:
            raise ValueError("interprete {} ({}) : {}".format(
                interpreter.id, interpreter.source, e))
    return None


def extract(message, interpreters):
    """Renvoie [(message d'un echantillon, interprete, resultats)].
    Leve ValueError comme le ferait l'import dans Bika."""
    parts = split_message(message) if is_composite(message) else [message]
    out = []
    for part in parts:
        interpreter = find_interpreter(part, interpreters)
        if interpreter is None:
            out.append((part, None, []))
            continue
        interpreter.read(part)
        try:
            results = interpreter.get_results_data()
        except ValueError as e:
            raise ValueError("interprete {} : {}".format(interpreter.id, e))
        out.append((part, interpreter, results))
    return out
