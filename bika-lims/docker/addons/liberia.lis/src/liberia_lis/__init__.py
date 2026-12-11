# -*- coding: utf-8 -*-
try:
    from senaite.lis2a.api import message as _msgapi  # noqa: F401
except ImportError:
    # Hors Plone (tests de tests/), senaite.lis2a n'est pas installé
    pass
else:
    from liberia_lis import patches
    patches.apply()

try:
    from bika.coa.storage import PdfReportStorageAdapter as _coa  # noqa: F401
except ImportError:
    pass
else:
    from liberia_lis import patches_coa
    patches_coa.apply()
