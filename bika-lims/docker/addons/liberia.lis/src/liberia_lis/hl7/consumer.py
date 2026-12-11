# -*- coding: utf-8 -*-
"""Module d'import HL7 pour Bika LIMS, appelé par la route /push de
senaite.jsonapi sous le nom "liberia.lis.hl7.import".

senaite-hl7-server envoie {"consumer": "liberia.lis.hl7.import",
"messages": "<texte HL7>"} (option -m hl7). Chaque résultat OBX retenu est
écrit dans l'analyse correspondante avec la fonction d'import de
senaite.lis2a (même logique que pour l'ASTM : échantillon reçu, analyse non
soumise, résultat écrit puis soumis).
"""

import logging

from DateTime import DateTime
from liberia_lis.hl7 import extract_results
from liberia_lis.hl7 import string_types
from senaite.jsonapi.interfaces import IPushConsumer
from senaite.lis2a.api import analysis as anapi  # import_result corrige par liberia_lis.patches
from zope.interface import implementer

logger = logging.getLogger("liberia.lis.hl7")


@implementer(IPushConsumer)
class HL7PushConsumer(object):
    """Adaptateur IPushConsumer pour les messages HL7 v2 ORU^R01."""

    def __init__(self, data):
        self.data = data

    def process(self):
        messages = self.data.get("messages")
        if not messages:
            raise ValueError("Aucun message HL7 recu")
        if isinstance(messages, string_types):
            messages = [messages]

        imported, total = 0, 0
        for message in messages:
            interpreter_id, results = extract_results(message)
            for data in results:
                total += 1
                if data.get("capture_date"):
                    data["capture_date"] = DateTime(data["capture_date"])
                try:
                    if anapi.import_result(data):
                        imported += 1
                except Exception as exc:  # un résultat en échec ne bloque pas les autres
                    logger.error("HL7 %s : echec de l import de %r : %s",
                                 interpreter_id, data, exc)

            logger.info("HL7 %s : %d/%d resultat(s) importe(s)",
                        interpreter_id, imported, total)

        # Comme senaite.lis2a : True dès que le message a été traité.
        # Les résultats sans échantillon ou analyse correspondants sont
        # journalisés et restent dans l'archive de la passerelle.
        return True
