# translate_keys.py
# Usage: python translate_keys.py --input translations_en.json --targets fr es de ar --outdir static/i18n
# Requires: requests (pip install requests)

import requests
import json
import argparse
import time

# Public instance (use another if you prefer)
LIBRETRANSLATE_URL = "https://libretranslate.de/translate"

def translate_text(text, source='en', target='fr'):
    payload = {
        'q': text,
        'source': source,
        'target': target,
        'format': 'text'
    }
    # If using an instance that requires an API key: add {'api_key': 'YOUR_KEY'}
    resp = requests.post(LIBRETRANSLATE_URL, data=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()['translatedText']

def translate_keys(input_json, targets, outdir, pause=1.0):
    with open(input_json, 'r', encoding='utf-8') as f:
        keys = json.load(f)  # { "overview.welcome": "Welcome back, {{ investor.name|default:\"Investor\" }}", ... }

    for target in targets:
        out = {}
        print(f"Translating to {target}...")
        for k, v in keys.items():
            # Don't translate template directives — but most strings are plain English text.
            try:
                translated = translate_text(v, source='en', target=target)
            except Exception as e:
                print(f"  Failed translating key {k}: {e}")
                translated = v
            out[k] = translated
            time.sleep(pause)  # be polite / avoid rate limits

        out_path = f"{outdir}/translations_{target}.json"
        with open(out_path, 'w', encoding='utf-8') as g:
            json.dump(out, g, ensure_ascii=False, indent=2)
        print(f"  Wrote {out_path}")

if __name__ == "__main__":
    parser =# translate_keys.py
# Usage: python translate_keys.py --input translations_en.json --targets fr es de ar --outdir static/i18n
# Requires: requests (pip install requests)

import requests
import json
import argparse
import time

# Public instance (use another if you prefer)
LIBRETRANSLATE_URL = "https://libretranslate.de/translate"

def translate_text(text, source='en', target='fr'):
    payload = {
        'q': text,
        'source': source,
        'target': target,
        'format': 'text'
    }
    # If using an instance that requires an API key: add {'api_key': 'YOUR_KEY'}
    resp = requests.post(LIBRETRANSLATE_URL, data=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()['translatedText']

def translate_keys(input_json, targets, outdir, pause=1.0):
    with open(input_json, 'r', encoding='utf-8') as f:
        keys = json.load(f)  # { "overview.welcome": "Welcome back, {{ investor.name|default:\"Investor\" }}", ... }

    for target in targets:
        out = {}
        print(f"Translating to {target}...")
        for k, v in keys.items():
            # Don't translate template directives — but most strings are plain English text.
            try:
                translated = translate_text(v, source='en', target=target)
            except Exception as e:
                print(f"  Failed translating key {k}: {e}")
                translated = v
            out[k] = translated
            time.sleep(pause)  # be polite / avoid rate limits

        out_path = f"{outdir}/translations_{target}.json"
        with open(out_path, 'w', encoding='utf-8') as g:
            json.dump(out, g, ensure_ascii=False, indent=2)
        print(f"  Wrote {out_path}")

if __name__ == "__main__":
    parser =