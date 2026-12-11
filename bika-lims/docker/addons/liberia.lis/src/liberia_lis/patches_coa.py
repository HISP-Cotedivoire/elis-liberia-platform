# -*- coding: utf-8 -*-
"""Correctif de bika.coa : rapports generes en lot qui publient le mauvais echantillon.

Quand on genere plusieurs rapports d'un coup avec un modele "un rapport par
echantillon" (bika.coa:Single.pt), bika.coa (ajax.py) reutilise le meme
dictionnaire "metadata" pour tous les rapports et ne fait qu'y remplacer
"contained_requests" a chaque tour. Le stockage garde une reference a ce
dictionnaire : a la fin, tous les rapports pointent vers le DERNIER echantillon.

Consequence : "Publier" ou "Envoyer par courriel" depuis la liste des rapports
ne publie (ou n'envoie) que ce dernier echantillon, sans aucun message d'erreur.

Correctif : le stockage prend une copie des metadonnees a chaque rapport.
Les rapports deja enregistres avec la mauvaise valeur ne sont pas modifies.
"""
import copy


def copy_metadata(store):
    """Enveloppe store() pour qu'il travaille sur une copie des metadonnees."""
    if getattr(store, "_liberia_lis", False):
        return store

    def wrapper(self, pdf, html, uids, metadata=None, *args, **kwargs):
        metadata = copy.deepcopy(metadata) if metadata else metadata
        return store(self, pdf, html, uids, metadata, *args, **kwargs)

    wrapper._liberia_lis = True
    wrapper.__doc__ = store.__doc__
    return wrapper


def apply():
    from bika.coa.storage import PdfReportStorageAdapter
    PdfReportStorageAdapter.store = copy_metadata(PdfReportStorageAdapter.store)
