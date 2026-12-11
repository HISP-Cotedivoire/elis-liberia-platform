"""Correctifs locaux appliques a senaite.astm au moment de la construction de l'image.

1. Champs en trop : certains automates (Beckman DxH 500/520) envoient plus de
   champs que la norme LIS2-A2 n'en definit (ex. un 15e champ "90" dans les
   enregistrements R). senaite.astm rejetait alors le message entier
   ("Could not wrap 'R' record"). On ignore desormais les champs en trop.
"""
import sys

path = sys.argv[1] + "/src/senaite/astm/mapping.py"
src = open(path).read()
old = "        values = dict(zip_longest(fieldnames, args))\n"
new = ("        # liberia : ignorer les champs envoyes au-dela de ceux definis\n"
       "        values = dict(zip(fieldnames, args))\n")
if new in src:
    print("deja applique :", path)
elif old in src:
    open(path, "w").write(src.replace(old, new))
    print("applique :", path)
else:
    sys.exit("ECHEC : code de mapping.py inattendu, correctif a revoir")
