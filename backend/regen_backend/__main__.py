"""python -m regen_backend serve [--host 127.0.0.1] [--port 8080]   start the API (and live ingest with KNMI_NOTIFY_KEY)
python -m regen_backend fetch                                     fetch the newest file of each source once, and fill in
                                                                  the history of the last day (metingen.sqlite, radar-uur/)
python -m regen_backend modellen                                  the model worker: HARMONIE and its ensemble (fase 2)
python -m regen_backend hartslag                                  one heartbeat to HARTSLAG_URL (timer regen-hartslag)
python -m regen_backend reservekopie                              the nightly copy of the databases (timer regen-reservekopie)
python -m regen_backend kopie-buiten                              the newest copy encrypted to R2 (after regen-reservekopie)"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import threading

from .api import create_app
from .config import settings
from .history import PAST_HOURS, History
from .ingest import Ingest
from .store import Store


def main() -> None:
    ap = argparse.ArgumentParser(prog='regen_backend')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sv = sub.add_parser('serve')
    sv.add_argument('--host', default='127.0.0.1')
    sv.add_argument('--port', type=int, default=8080)
    sv.add_argument('--no-fetch', action='store_true', help='niet bij het starten ophalen, alleen wat al op schijf staat')
    fe = sub.add_parser('fetch')
    mo = sub.add_parser('modellen', help='de modelverwerking (fase 2): HARMONIE en het HARMONIE-ensemble van het KNMI')
    mo.add_argument('--niet-inhalen', action='store_true', help='bij het starten niets ophalen, alleen nieuwe runs')
    sub.add_parser('hartslag', help='één hartslag naar HARTSLAG_URL: /health en de vrije schijfruimte')
    sub.add_parser('reservekopie', help='een kopie van metingen.sqlite en modelruns.sqlite in reservekopie/')
    sub.add_parser('kopie-buiten', help='de nieuwste kopie versleuteld naar Cloudflare R2 (restic, /etc/regen/kopie.env)')
    for p in (sv, fe):  # locally a few hours spare the key: a whole day is about 470 requests of the 1.000 an hour
        p.add_argument('--aanvullen-uren', type=int, default=PAST_HOURS + 1, metavar='N',
                       help='zoveel uur terug de metingen aanvullen die ontbreken (standaard %(default)s, 0 = niet)')
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')

    s, store = settings(), Store()
    if args.cmd == 'modellen':
        from .models import ModelWorker
        ModelWorker(s).run_forever(catch_up=not args.niet_inhalen)
        return
    if args.cmd == 'hartslag':
        from .beheer import heartbeat
        url = os.environ.get('HARTSLAG_URL', '')
        result = heartbeat(s.data_dir, url)
        logging.info('hartslag: %s%s', result, '' if url else ' (geen HARTSLAG_URL: niets verstuurd)')
        return
    if args.cmd == 'reservekopie':
        from .beheer import backup
        try:
            for path in backup(s.data_dir):
                logging.info('reservekopie: %s (%.1f MB)', path, os.path.getsize(path) / 1e6)
        except Exception:  # noqa: BLE001 - a failed copy must show as a failed timer run
            logging.exception('reservekopie mislukt')
            sys.exit(1)
        return
    if args.cmd == 'kopie-buiten':
        if not os.environ.get('RESTIC_REPOSITORY'):
            logging.info('kopie-buiten: niet ingesteld (geen /etc/regen/kopie.env, zie regen-kopiesleutels); niets gedaan')
            return
        from .beheer import offsite
        try:
            logging.info('kopie-buiten: %s', offsite(s.data_dir))
        except Exception:  # noqa: BLE001 - a failed copy must show as a failed run; the heartbeat notices it too
            logging.exception('kopie-buiten mislukt')
            sys.exit(1)
        return
    history = History(s.data_dir)
    ingest = Ingest(s, store, history=history)
    if args.cmd == 'fetch':
        ingest.fetch_latest()
        ingest.backfill(hours=args.aanvullen_uren)
        for kind, err in store.errors.items():
            logging.error('%s: %s', kind, err[1])
        return

    def startup():
        # QA-15: only what is on disk before the API answers (seconds). Fetching from the KNMI waits up to 60 s per
        # request; until 6 December it came first, so a slow KNMI kept the API down (Cloudflare: 502) after every start.
        ingest.load_from_disk()

        def rest():
            if not args.no_fetch:
                ingest.fetch_latest()
            ingest.start_listening()
            if not args.no_fetch:
                ingest.backfill(hours=args.aanvullen_uren)

        threading.Thread(target=rest, name='opstarten', daemon=True).start()
        if s.notify_key:  # QA-17: without live updates (locally) there is nothing to watch
            from .beheer import start_watchdog
            start_watchdog(store)

    import uvicorn
    # no access log: a request line holds the user's position, and the server does not keep positions
    from .eigen import from_env
    from .models import stores
    uvicorn.run(create_app(store, startup, history, stores(s.data_dir), data_dir=s.data_dir, own=from_env()), host=args.host, port=args.port, log_level='info', proxy_headers=True,
                access_log=False)


if __name__ == '__main__':
    main()
