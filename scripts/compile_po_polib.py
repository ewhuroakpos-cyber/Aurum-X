#!/usr/bin/env python3
"""
Compile all locale/*.*/LC_MESSAGES/django.po -> django.mo using polib.
Run: python scripts/compile_po_polib.py
"""
from pathlib import Path
import polib

ROOT = Path(__file__).resolve().parents[1]
LOCALE = ROOT / 'locale'

for lang_dir in LOCALE.iterdir():
    lc_messages = lang_dir / 'LC_MESSAGES'
    if lc_messages.exists():
        po = lc_messages / 'django.po'
        mo = lc_messages / 'django.mo'
        if po.exists():
            print('Compiling', po)
            p = polib.pofile(str(po))
            p.save_as_mofile(str(mo))
            print('Wrote', mo)
        else:
            print('No django.po in', lc_messages)
    else:
        print('No LC_MESSAGES for', lang_dir)

print('Done')
