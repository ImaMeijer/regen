"""Bewaking van de backend (F19): controleert /health en geeft via een GitHub-issue een seintje als het misgaat.

Gaat de controle mis, dan wacht het script WACHT seconden en kijkt nog eens, zodat een bron die een paar minuten
te laat is geen loos alarm geeft. Gaat ook de tweede controle mis, dan opent het een issue met het label 'storing'
en noemt het de eigenaar van de repo, zodat GitHub een melding stuurt. Staat er al een storing open, dan gebeurt
er niets tot alles weer in orde is; dan sluit het dat issue met een opmerking. Een storing geeft zo één melding
bij het begin en één bij het einde. Loopt dit script zelf vast (bijvoorbeeld omdat gh faalt), dan faalt de run
en mailt GitHub ook.

Draait in .github/workflows/bewaking.yml. Lokaal proberen zonder iets op GitHub te veranderen:
    python -I .github/scripts/bewaking.py --droog
Een storing nabootsen (een adres dat 404 geeft), zonder te wachten:
    python -I .github/scripts/bewaking.py --droog --url https://api.regenapp.nl/bestaat-niet --wacht 0
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
import zoneinfo

URL = 'https://api.regenapp.nl/health'
WACHT = 300
LABEL = 'storing'
TITEL = 'Storing: api.regenapp.nl'
NL = zoneinfo.ZoneInfo('Europe/Amsterdam')
SERVER_HINT = ('Cloudflare bereikt de server niet. Kijk op de server of de backend en de tunnel draaien: '
               '`ssh -i ~/.ssh/regen_server root@62.83.153.216 systemctl status regen-backend cloudflared`.')


def nu_nl() -> str:
    return dt.datetime.now(NL).strftime('%d-%m-%Y %H:%M')


def meld(tekst: str) -> None:
    """Naar het logboek van de run en naar de samenvatting die GitHub boven de run laat zien."""
    print(tekst)
    pad = os.environ.get('GITHUB_STEP_SUMMARY')
    if pad:
        with open(pad, 'a', encoding='utf-8') as f:
            f.write(tekst + '\n\n')


def controleer(url: str) -> tuple[bool, str, str]:
    """(in orde, korte reden, toelichting in markdown)."""
    req = urllib.request.Request(url, headers={'User-Agent': 'regen-bewaking (GitHub Actions)', 'Cache-Control': 'no-cache'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            code, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        return (False, 'api.regenapp.nl is niet bereikbaar',
                f'`{e}`\n\nDNS of Cloudflare zelf geeft geen antwoord. Kijk bij Cloudflare (regenapp.nl) en op de server: '
                '`ssh -i ~/.ssh/regen_server root@62.83.153.216 systemctl status regen-backend cloudflared`.')
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    if code == 200 and isinstance(data, dict) and data.get('ok') is True:
        return True, 'in orde', ''
    if isinstance(data, dict) and isinstance(data.get('sources'), dict):
        regels = []
        for naam, s in data['sources'].items():
            if s.get('fresh'):
                continue
            leeftijd = f"{s['age_minutes']:.0f} minuten oud" if s.get('age_minutes') is not None else 'nog geen gegevens'
            fout = s.get('last_error') or {}
            regels.append(f'- **{naam}**: {leeftijd}'
                          + (f"; laatste fout om {fout.get('at')}: `{fout.get('message')}`" if fout else ''))
        uitleg = '\n'.join(regels) or '- geen bron gemeld'
        return (False, f'HTTP {code}, een of meer bronnen zijn te oud',
                f'{uitleg}\n\nDe server draait, maar krijgt geen verse gegevens. Kijk in het logboek: '
                '`ssh -i ~/.ssh/regen_server root@62.83.153.216 journalctl -u regen-backend -n 50` voor radar, metingen '
                'en waarschuwingen, `journalctl -u regen-modellen -n 50` voor de modellen (harmonie, harmonie_eps, ecmwf).\n\n'
                f'```json\n{json.dumps(data, indent=2, ensure_ascii=False)}\n```')
    tekst = body[:800].decode('utf-8', 'replace').strip()
    hint = SERVER_HINT if code in (502, 503, 504, 520, 521, 522, 523, 524, 530) else ''
    return False, f'HTTP {code}', f'{hint}\n\n```\n{tekst}\n```'.strip()


def gh(*args: str, droog: bool = False) -> str:
    if droog:
        print('[droog, niet uitgevoerd] gh', ' '.join(args))
        return ''
    return subprocess.run(['gh', *args], check=True, capture_output=True, text=True, encoding='utf-8').stdout


def open_storing() -> dict | None:
    uit = gh('issue', 'list', '--label', LABEL, '--state', 'open', '--json', 'number,createdAt', '--limit', '1')
    lijst = json.loads(uit or '[]')
    return lijst[0] if lijst else None


def eigenaar() -> str:
    return os.environ.get('GITHUB_REPOSITORY_OWNER') or gh('repo', 'view', '--json', 'owner', '--jq', '.owner.login').strip()


def aantal(n: int, enkel: str, meer: str) -> str:
    return f'{n} {enkel if n == 1 else meer}'


def duur(sinds_iso: str) -> str:
    minuten = int((dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(sinds_iso)).total_seconds() // 60)
    rest = aantal(minuten % 60, 'minuut', 'minuten')
    return f'{minuten // 60} uur en {rest}' if minuten >= 60 else rest


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--url', default=os.environ.get('URL') or URL)
    ap.add_argument('--wacht', type=int, default=int(os.environ.get('WACHT') or WACHT), help='seconden tussen de twee controles')
    ap.add_argument('--droog', action='store_true', help='niets op GitHub veranderen, alleen laten zien wat er zou gebeuren')
    a = ap.parse_args()

    storing = open_storing()
    ok, reden, uitleg = controleer(a.url)
    if ok:
        meld(f'{a.url}: in orde ({nu_nl()}).')
        if storing:
            gh('issue', 'close', str(storing['number']), '--comment',
               f'Weer in orde om {nu_nl()}. Dit issue stond {duur(storing["createdAt"])} open.', droog=a.droog)
            meld(f'Storing #{storing["number"]} gesloten.')
        return

    if storing:
        meld(f'{a.url}: nog steeds niet in orde ({reden}); storing #{storing["number"]} staat al open.')
        return

    meld(f'{a.url}: eerste controle niet in orde ({reden}); over {a.wacht} seconden nog eens.')
    time.sleep(a.wacht)
    ok, reden, uitleg = controleer(a.url)
    if ok:
        meld('Bij de tweede controle weer in orde; geen melding.')
        return

    wacht = aantal(a.wacht // 60, 'minuut', 'minuten') if a.wacht >= 60 else aantal(a.wacht, 'seconde', 'seconden')
    body = (f'@{eigenaar()} de bewaking van {a.url} slaat alarm ({nu_nl()}).\n\n'
            f'**Wat er mis is:** {reden}.\n\n{uitleg}\n\n'
            f'Twee controles met {wacht} ertussen gingen allebei mis. Dit issue gaat vanzelf dicht zodra '
            '`/health` weer in orde is. Wat er op de server kan, staat in `backend/README.md` onder "De server".')
    gh('label', 'create', LABEL, '--color', 'B60205', '--force',
       '--description', 'Bewaking: api.regenapp.nl is niet in orde', droog=a.droog)
    url = gh('issue', 'create', '--title', TITEL, '--label', LABEL, '--body', body, droog=a.droog).strip()
    meld(f'Storing gemeld: {url or "(droog)"} ({reden}).')


if __name__ == '__main__':
    main()
