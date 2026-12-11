# -*- coding: utf-8 -*-
"""Correctif de senaite.lis2a : lire les messages tels que senaite-astm-server les envoie.

Avec le format lis2a, senaite-astm-server envoie :
- des enregistrements séparés par "\r", le séparateur de la norme ASTM E1394 / LIS2-A2 ;
- les caractères de contrôle de fin de trame restés collés aux enregistrements :
  ETB (\x17) après chaque enregistrement, ETX (\x03) à la fin.

senaite.lis2a ne découpe que sur "\n" et ne retire que les espaces. Il ne
reconnaît alors que l'en-tête H : l'interprète est trouvé, mais aucun
enregistrement R ne l'est, et rien n'est importé, sans aucune erreur.

On remplace get_raw_records : découpage sur "\r\n", "\r" et "\n", puis retrait
des espaces et des caractères de contrôle ASTM (STX, ETX, EOT, ENQ, ETB). Les
autres fonctions de senaite.lis2a.api.message l'appellent par son nom dans le
module : elles prennent donc toutes la nouvelle version.

Second correctif : table de correspondance des codes de test (keyword_map).
senaite.lis2a exige que le code envoye par l'automate soit le mot-cle de
l'analyse Bika. Un interprete ASTM peut maintenant declarer, comme en HL7 :
  "keyword_map": {"413": "ALB"}       code de l'automate -> mot-cle Bika
  "keep_unmapped_keywords": false     un code absent de la table est ignore
                                      (true, par defaut : il est garde tel quel)
Sans keyword_map, rien ne change.

Troisieme correctif : un champ ou un composant absent est lu comme vide, et
les espaces de bourrage sont retires (un Sysmex envoie l'ID "      27" : Bika
cherche l'echantillon par egalite exacte et ne le trouverait jamais).
senaite.lis2a leve alors ValueError("Missing ..."), et cette erreur arrete
tout l'import du message, meme quand elle vient d'un interprete qui ne
concerne pas cet automate. Exemple : l'interprete c111 lit H.4 composant 1 ;
un Pentra XLR envoie H.4 = "ABX" (un seul composant) : sans ce correctif,
tous les messages du Pentra sont rejetes des que l'interprete c111 existe.

Quatrieme correctif : decoupage par echantillon (split_message). senaite.lis2a
remonte d'un niveau a chaque type d'enregistrement deja vu, y compris pour les
commentaires (C) et les enregistrements fabricant (M). Un Sysmex XN envoie
H, P, C, O, C, R... : au second C, l'enregistrement O (et donc l'ID
d'echantillon) est perdu et rien n'est importe. Selon LIS2-A2, C et M se
rattachent a l'enregistrement qui les precede : ils ne changent plus le niveau.

Cinquieme correctif : un resultat sans date (R.12 / R.11 vides, ex. cobas
c311, Hitachi, sous-resultats GeneXpert) faisait planter to_date (len(None))
et tout le message etait rejete. Sans date, on prend l'heure de reception,
comme senaite.lis2a le fait deja pour une date illisible.
"""
import re

_LINE_BREAKS = re.compile(r"\r\n|\r|\n")

# Espaces + STX (\x02), ETX (\x03), EOT (\x04), ENQ (\x05), ETB (\x17)
_STRIP_CHARS = " \t\x02\x03\x04\x05\x17"


def get_raw_records(message):
    """Returns a list with the records of the LIS2-A message"""
    lines = [line.strip(_STRIP_CHARS) for line in _LINE_BREAKS.split(message)]
    return [line for line in lines if line]


def is_header_record(record):
    """Meme regle que senaite.lis2a : H suivi des 4 delimiteurs distincts."""
    return (bool(re.match(r"^H\W{5}", record)) and record[1] == record[5]
            and len(set(record[1:5])) == 4)


def split_message(message):
    """Un message par echantillon. Les enregistrements communs (H, P...)
    sont repetes dans chacun. C et M ne changent pas le niveau."""
    messages, current = [], []
    for record in get_raw_records(message):
        if not current:
            if is_header_record(record):
                current.append(record)
            continue
        record_type = record[0]
        types = [r[0] for r in current]
        if record_type in "CMR" or record_type not in types:
            current.append(record)
            continue
        messages.append("\n".join(current))
        current = current[:types.index(record_type)] + [record]
    if current:
        messages.append("\n".join(current))
    return messages


def get_value_at(record, position, field_delimiter="|",
                 component_delimiter="^"):
    """Valeur a la position (champ, composant), sans espaces autour ; "" si
    elle n'existe pas."""
    if isinstance(position, int):
        position = (position, 0)
    fields = record.split(field_delimiter)
    if len(fields) <= position[0]:
        return ""
    components = fields[position[0]].split(component_delimiter)
    if len(components) <= position[1]:
        return ""
    return components[position[1]].strip()


def map_keywords(interpreter, keywords):
    """Applique keyword_map de l'interprete (un dict) aux codes lus dans un
    enregistrement R. Renvoie la liste des mots-cles Bika."""
    keyword_map = interpreter.get("keyword_map") or {}
    keep = interpreter.get("keep_unmapped_keywords", True)
    if not keyword_map and keep:
        return keywords
    mapped = []
    for code in keywords:
        keyword = keyword_map.get(code) or (code if keep else None)
        if keyword and keyword not in mapped:
            mapped.append(keyword)
    return mapped


def is_detection_limit(result):
    """"< 1.20" ou "> 500" : resultat sous / au-dessus de la limite de detection."""
    result = (result or "").strip()
    return len(result) > 1 and result[0] in ("<", ">")


def wrap_import_result(anapi):
    """Garde l'operande des limites de detection ("< 1.20").

    senaite.lis2a retire le "<" et le range a part avant setResult("1.20") ;
    senaite.core 2.x l'efface alors (analyse sans liste de limites) : Bika
    affichait 1.20 comme une vraie mesure. On laisse le resultat entier a
    setResult, qui gere l'operande si la saisie manuelle de limite est permise.
    """
    original = anapi.import_result
    if getattr(original, "_liberia_lis", False):
        return

    def import_result(data):
        result = anapi.stringify(data.get("result"))
        ids = list(set(data.get("id") or []))
        keywords = data.get("keyword")
        if is_detection_limit(result) and ids and keywords:
            analysis = anapi.search_analysis(ids, keywords)
            if analysis:
                analysis.setAllowManualDetectionLimit(True)
        return original(data)

    import_result._liberia_lis = True
    anapi.import_result = import_result
    # le "<" reste dans le resultat : c'est setResult qui le traite
    anapi.is_detection_limit = lambda result: False


def apply():
    from senaite.lis2a.api import message as msgapi
    msgapi.get_raw_records = get_raw_records
    msgapi.get_value_at = get_value_at
    msgapi.split_message = split_message

    from senaite.lis2a.api import analysis as anapi
    wrap_import_result(anapi)

    from senaite.lis2a.interpreter import Interpreter
    original = Interpreter.get_analysis_keywords
    if getattr(original, "_liberia_lis", False):
        return

    def get_analysis_keywords(self, record):
        return map_keywords(self, original(self, record))

    get_analysis_keywords._liberia_lis = True
    Interpreter.get_analysis_keywords = get_analysis_keywords

    original_to_date = Interpreter.to_date

    def to_date(self, ansi_str, *args, **kwargs):
        return original_to_date(self, ansi_str or "", *args, **kwargs)

    Interpreter.to_date = to_date
