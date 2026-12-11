# -*- coding: utf-8 -*-
# Module local (charge par la ligne "zcml += liberia_lis" du buildout) : enregistre le dossier des interprètes LIS2-A2 des automates du projet.
from setuptools import find_packages
from setuptools import setup

setup(
    name="liberia.lis",
    version="1.1.0",
    description="Interpretes ASTM (LIS2-A2) et import HL7 v2 des automates - projet LIS Liberia",
    license="GPLv2",
    packages=find_packages("src"),
    package_dir={"": "src"},
    include_package_data=True,
    zip_safe=False,
    install_requires=[
        "setuptools",
        "senaite.lis2a",
    ],
)
