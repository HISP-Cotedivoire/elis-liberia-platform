#!/usr/bin/env python
"""Vérifie que chaque protocole activé (PROTOCOLS) écoute."""
import os
import socket
import sys
import urllib.request

protocols = os.environ.get("PROTOCOLS", "astm").replace(" ", "").split(",")
try:
    if "astm" in protocols:
        # Point d'administration du serveur ASTM (lecture seule, limité au conteneur)
        port = os.environ.get("ASTM_ADMIN_PORT", "4011")
        urllib.request.urlopen("http://127.0.0.1:{}/stats".format(port), timeout=3)
    if "hl7" in protocols:
        port = int(os.environ.get("HL7_PORT", "2575"))
        socket.create_connection(("127.0.0.1", port), 3).close()
except Exception as exc:
    print("KO : {}".format(exc))
    sys.exit(1)
print("OK : {}".format(",".join(protocols)))
