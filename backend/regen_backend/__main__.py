"""python -m regen_backend serve [--host 127.0.0.1] [--port 8080]   start the API (and live ingest with KNMI_NOTIFY_KEY)
python -m regen_backend fetch                                     fetch the newest file of each source once"""
from __future__ import annotations

import argparse
import logging

from .api import create_app
from .config import settings
from .ingest import Ingest
from .store import Store


def main() -> None:
    ap = argparse.ArgumentParser(prog='regen_backend')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sv = sub.add_parser('serve')
    sv.add_argument('--host', default='127.0.0.1')
    sv.add_argument('--port', type=int, default=8080)
    sv.add_argument('--no-fetch', action='store_true', help='niet bij het starten ophalen, alleen wat al op schijf staat')
    sub.add_parser('fetch')
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')

    s, store = settings(), Store()
    ingest = Ingest(s, store)
    if args.cmd == 'fetch':
        ingest.fetch_latest()
        for kind, err in store.errors.items():
            logging.error('%s: %s', kind, err[1])
        return

    def startup():
        ingest.load_from_disk()
        if not args.no_fetch:
            ingest.fetch_latest()
        ingest.start_listening()

    import uvicorn
    # no access log: a request line holds the user's position, and the server does not keep positions
    uvicorn.run(create_app(store, startup), host=args.host, port=args.port, log_level='info', proxy_headers=True,
                access_log=False)


if __name__ == '__main__':
    main()
