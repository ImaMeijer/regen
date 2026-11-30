#!/usr/bin/env bash
# Draait de zelftests (index.html?test=1) in headless Chrome en faalt als er één test niet slaagt.
# Zonder netwerk naar buiten: de tests mogen niet afhangen van Open-Meteo, Buienradar of PDOK.
# Lokaal (Windows, Git Bash): PYTHON=python CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe" \
#   CHROME_ARGS="--user-data-dir=C:\\pad\\naar\\lege\\map" bash .github/scripts/zelftest.sh
set -euo pipefail
cd "$(dirname "$0")/../.."

PY=${PYTHON:-python3}
CHROME=${CHROME:-$(command -v google-chrome || command -v google-chrome-stable || command -v chromium || command -v chromium-browser)}
PORT=${PORT:-8799}
OUT=${OUT:-zelftest-dom.html}

"$PY" -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
server=$!
trap 'kill $server 2>/dev/null || true' EXIT
for _ in $(seq 1 50); do curl -sf "http://127.0.0.1:$PORT/index.html" >/dev/null && break; sleep 0.2; done

# Europe/Amsterdam: de tests rekenen met Nederlandse kloktijden (zomertijd, zon op en onder)
TZ=Europe/Amsterdam "$CHROME" --headless=new --disable-gpu --no-sandbox --no-first-run --lang=nl-NL \
  --window-size=420,900 --host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1" \
  --virtual-time-budget=30000 ${CHROME_ARGS:-} \
  --dump-dom "http://127.0.0.1:$PORT/index.html?test=1" > "$OUT" 2>/dev/null

"$PY" - "$OUT" <<'PY'
import html, os, re, sys
sys.stdout.reconfigure(encoding='utf-8')
dom =open(sys.argv[1], encoding='utf-8').read()
m = re.search(r'Zelftest: (\d+)/(\d+) geslaagd', dom)
fails = [html.unescape(f) for f in re.findall(r'<div class="fail">(.*?)</div>', dom, re.S)]
summary = os.environ.get('GITHUB_STEP_SUMMARY')
lines = [f'## {m.group(0)}' if m else '## Zelftest gaf geen resultaat (tests.js niet geladen of vastgelopen)']
lines += [f'- {f}' for f in fails]
print('\n'.join(lines))
if summary:
    open(summary, 'a', encoding='utf-8').write('\n'.join(lines) + '\n')
ok = m and m.group(1) == m.group(2) and int(m.group(2)) > 0 and not fails
sys.exit(0 if ok else 1)
PY
