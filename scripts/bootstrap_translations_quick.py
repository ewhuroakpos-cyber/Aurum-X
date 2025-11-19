#!/usr/bin/env python3
"""
Quick bootstrap: create .po files for target locales from `templates/base.html` using the English
strings as msgid and, when available, reuse translations already present in the client-side
`translations` object (fr, es, ar). This avoids calling external services and is safe offline.

Run: python scripts/bootstrap_translations_quick.py
"""
from pathlib import Path
import re
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_BASE = PROJECT_ROOT / 'templates' / 'base.html'
LOCALE_DIR = PROJECT_ROOT / 'locale'

TARGET_LOCALES = [
    'de', 'fr', 'es', 'it', 'pl',
    'zh', 'ja', 'ko', 'hi', 'vi',
    'sw', 'ar', 'pt', 'fr', 'am'
]


def extract_translations(html_text: str, locale: str):
    # Find locale block like "fr: { ... }" and parse 'k': 'v' pairs (single-quoted)
    m = re.search(rf"\b{locale}\s*:\s*\{{", html_text)
    if not m:
        return {}
    start = m.end()
    idx = start
    depth = 1
    while idx < len(html_text) and depth > 0:
        ch = html_text[idx]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        idx += 1
    block = html_text[start:idx-1]
    pattern = re.compile(r"'(?P<k>[^']+)'\s*:\s*'(?P<v>(?:\\'|[^'])*?)'\s*,?", re.DOTALL)
    res = {}
    for mm in pattern.finditer(block):
        k = mm.group('k')
        v = mm.group('v').replace("\\'", "'")
        res[k] = v
    return res


def write_po(path, entries, lang):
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
            fh.write(f"msgid \"{msgid.replace('\\', '\\\\').replace('"', '\\\"')}\"\n")
            fh.write(f"msgstr \"{msgstr.replace('\\', '\\\\').replace('"', '\\\"')}\"\n\n")


def main():
    if not TEMPLATES_BASE.exists():
        print('templates/base.html not found; run script from project root')
        sys.exit(2)
    html = TEMPLATES_BASE.read_text(encoding='utf-8')
    # Extract English map
    en_map = extract_translations(html, 'en')
    # Extract other locales from the client-side translations if present
    client_locales = {}
    for lc in set(TARGET_LOCALES + ['fr','es','ar']):
        client_locales[lc] = extract_translations(html, lc)
    for lang in TARGET_LOCALES:
        d = LOCALE_DIR / lang / 'LC_MESSAGES'
        d.mkdir(parents=True, exist_ok=True)
        po = d / 'django.po'
        entries = {}
        for k, v in en_map.items():
            msgstr = client_locales.get(lang, {}).get(k, '')
            entries[k] = (v, msgstr)
        write_po(po, entries, lang)
        print('Wrote', po)
    print('Quick bootstrap complete. Run `python manage.py compilemessages` if you have msgfmt available.')

if __name__ == '__main__':
    main()
