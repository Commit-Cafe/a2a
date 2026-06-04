"""Verify MVP deployment: new Vue build is served at /."""
import httpx

r = httpx.get('http://127.0.0.1:7860/', timeout=3)
text = r.text
print('Status:', r.status_code)
print('Length:', len(text), 'bytes')
print('--- first 600 chars ---')
print(text[:600])
print('--- markers ---')
print('  Has <div id="app">:           ', '<div id="app">' in text)
print('  Has /src/main.js (dev mode):  ', '/src/main.js' in text)
print('  Has /assets/index-...js:     ', '/assets/index-' in text and '.js' in text)
print('  Has legacy Claude nav:        ', 'Claude 对话' in text)
print('  Has Geist/Multi-Agent title:  ', 'Multi-Agent' in text or 'GLM' in text)
print('  Has data-theme attr:          ', 'data-theme' in text)
print()

# Also test /assets/ serving
import re
m = re.search(r'/assets/([\w\.-]+\.js)', text)
if m:
    js_url = f'http://127.0.0.1:7860/assets/{m.group(1)}'
    r2 = httpx.get(js_url, timeout=3)
    print(f'  GET {js_url}')
    print(f'    status={r2.status_code}, length={len(r2.text)} bytes')
    print(f'    has createApp:        ', 'createApp' in r2.text)
    print(f'    has Vue Router:       ', 'createRouter' in r2.text or 'vue-router' in r2.text)
    print(f'    has Pinia:            ', 'defineStore' in r2.text)
    print(f'    has Geist variable:   ', 'Geist' in r2.text or 'wght' in r2.text)
