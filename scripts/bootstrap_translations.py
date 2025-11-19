#!/usr/bin/env python3
"""
Bootstrap client-side translation keys into Django .po files and optionally auto-translate via LibreTranslate.

Usage: python scripts/bootstrap_translations.py

What it does:
- Parses `templates/base.html` to extract the `translations.en` mapping used by client-side i18n.
- For a set of target locales, creates/merges `locale/<lang>/LC_MESSAGES/django.po` entries for each key,
  using the English string as msgid and optionally filling msgstr using LibreTranslate.

Notes:
- This script only bootstraps the client-side `data-i18n` keys. Server-side strings should still be
  extracted with `python manage.py makemessages -a` (we'll call that before running this script).
- LibreTranslate public instances may limit requests; the script will skip auto-translation if the
  translation endpoint is unreachable.

"""

from __future__ import annotations
import os
import re
import sys
import time
import json
from pathlib import Path
from typing import Dict

import requests

# --- Configuration ---
PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_BASE = PROJECT_ROOT / 'templates' / 'base.html'
LOCALE_DIR = PROJECT_ROOT / 'locale'

# Target locales: 5 European, 5 Asian, 5 African (best-effort, common codes)
TARGET_LOCALES = [
    # European
    'de', 'fr', 'es', 'it', 'pl',
    # Asian
    'zh', 'ja', 'ko', 'hi', 'vi',
    # African (best-effort, common & widely used / supported)
    'sw', 'ar', 'pt', 'fr', 'am'
]

# Preferred LibreTranslate endpoints to try
LIBRE_ENDPOINTS = [
    'https://libretranslate.de',
    'https://translate.argosopentech.com',
    'https://libretranslate.com'
]

# Pause between API calls to be polite (seconds)
SLEEP_BETWEEN = 0.35

# --- Helpers ---

def extract_translations_en(html_text: str) -> Dict[str, str]:
    """Extract the translations.en mapping from the JS translations object in the template.
    This uses a balanced-brace scan to find the `en: { ... }` block and then a regex to parse
    key: value pairs using single quotes.
    """
    m = re.search(r"const\s+translations\s*=\s*\{", html_text)
    if not m:
        raise RuntimeError('Could not find "const translations = {" in base template')

    start = m.end()
    # Find the 'en:' block inside the translations object
    en_m = re.search(r"\ben\s*:\s*\{", html_text[start:])
    if not en_m:
        raise RuntimeError('Could not find "en: {" block inside translations')
    en_start = start + en_m.end()  # position after the opening brace

    # Now find matching closing brace for this en block
    idx = en_start
    depth = 1
    text = html_text
    while idx < len(text) and depth > 0:
        ch = text[idx]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        idx += 1

    if depth != 0:
        raise RuntimeError('Could not find matching closing brace for en block')

    en_block = text[en_start:idx-1]

    # Parse lines like 'key': 'value', allowing escaped single quotes inside value
    pattern = re.compile(r"'(?P<k>[^']+)'\s*:\s*'(?P<v>(?:\\'|[^'])*?)'\s*,?", re.DOTALL)
    res = {}
    for m in pattern.finditer(en_block):
        k = m.group('k')
        v = m.group('v')
        # Unescape single quotes
        v = v.replace("\\'", "'")
        res[k] = v
    return res


def find_working_libre_endpoint():
    for base in LIBRE_ENDPOINTS:
        try:
            r = requests.get(base + '/languages', timeout=6)
            if r.status_code == 200:
                langs = r.json()
                codes = {l['code'] for l in langs}
                return base, codes
        except Exception:
            continue
    return None, set()


def ensure_locale_dirs(lang: str):
    d = LOCALE_DIR / lang / 'LC_MESSAGES'
    d.mkdir(parents=True, exist_ok=True)
    return d


def po_escape(s: str) -> str:
    # Escape backslashes and double quotes; preserve newlines as \n
    s = s.replace('\\', '\\\\')
    s = s.replace('"', '\\"')
    s = s.replace('\n', '\\n')
    return s


def write_po_file(path: Path, entries: Dict[str, str], lang: str):
    # Very small header
    header = (
        'msgid ""\n'
        'msgstr ""\n'
        '"Project-Id-Version: AurumX\\n"\n'
        '"POT-Creation-Date: 2025-10-28 00:00+0000\\n"\n'
        '"MIME-Version: 1.0\\n"\n'
        '"Content-Type: text/plain; charset=UTF-8\\n"\n'
        '"Content-Transfer-Encoding: 8bit\\n"\n'
        f'"Language: {lang}\\n"\n\n'
    )
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(header)
        for key, (msgid, msgstr) in entries.items():
            fh.write(f"#. data-i18n: {key}\n")
            fh.write(f"msgid \"{po_escape(msgid)}\"\n")
            fh.write(f"msgstr \"{po_escape(msgstr)}\"\n\n")


# --- Main ---

def main():
    if not TEMPLATES_BASE.exists():
        print(f'Could not find {TEMPLATES_BASE}; run this script from the project root.')
        sys.exit(2)

    html = TEMPLATES_BASE.read_text(encoding='utf-8')
    print('Parsing client-side translations from templates/base.html...')
    en_map = extract_translations_en(html)
    print(f'Found {len(en_map)} client-side keys (using English strings as msgids).')

    print('Checking for a working LibreTranslate endpoint...')
    endpoint, supported_codes = find_working_libre_endpoint()
    if endpoint:
        print('Using LibreTranslate at', endpoint)
    else:
        print('No LibreTranslate endpoint available; will create .po files with empty msgstr entries.')

    # Build entries per target locale
    skipped = []
    for lang in TARGET_LOCALES:
        print('\n--- processing', lang)
        locale_dir = ensure_locale_dirs(lang)
        po_path = locale_dir / 'django.po'

        entries = {}
        for key, en_text in en_map.items():
            entries[key] = (en_text, '')

        if endpoint and lang in supported_codes:
            print(f'Auto-translating {len(entries)} entries to {lang}...')
            for i, (key, (msgid, _)) in enumerate(entries.items(), start=1):
                try:
                    data = {
                        'q': msgid,
                        'source': 'en',
                        'target': lang,
                        'format': 'text'
                    }
                    r = requests.post(endpoint + '/translate', data=data, timeout=10)
                    if r.status_code == 200:
                        j = r.json()
                        translated = j.get('translatedText') or j.get('translation') or ''
                        entries[key] = (msgid, translated)
                    else:
                        print('  translate failed for', key, 'status', r.status_code)
                    time.sleep(SLEEP_BETWEEN)
                except Exception as exc:
                    print('  translate error for', key, exc)
                    time.sleep(SLEEP_BETWEEN)
        else:
            if endpoint:
                print(f'LibreTranslate available but does not advertise language "{lang}"; skipping auto-translate for this locale.')
            else:
                print('No LibreTranslate endpoint; leaving msgstr empty.')

        print('Writing', po_path)
        write_po_file(po_path, entries, lang)

    print('\nBootstrap complete. You should run:')
    print('  python manage.py makemessages -a   # to extract server-side strings (if not yet run)')
    print('  python manage.py compilemessages   # to compile .po -> .mo')
    print('\nNotes:')
    print('- If gettext/msgfmt are not installed on your system, makemessages/compilemessages may fail.\n  On Windows, install GNU gettext or use WSL.\n')


if __name__ == '__main__':
    main()
