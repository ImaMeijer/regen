"""Client for the KNMI Data Platform Open Data API (https://developer.dataplatform.knmi.nl/open-data-api).

The key stays on the server (KNMI fair use: never in an app). New files arrive through the notification service
(see ingest.py); this client lists the newest file once at start-up and downloads files by name."""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import tempfile
import urllib.error
import urllib.parse
import urllib.request

API = 'https://api.dataplatform.knmi.nl/open-data/v1'
log = logging.getLogger('regen.knmi')


def user_agent() -> str:
    """Who is asking (fair use of the KNMI: "a descriptive User-Agent ... and, if possible, how to reach you").
    REGEN_CONTACT in the environment adds an address, for example support@regenapp.nl once that address works."""
    contact = os.environ.get('REGEN_CONTACT', '').strip()
    return f'regen-backend/0.2 (+https://github.com/ImaMeijer/regen{"; " + contact if contact else ""})'


USER_AGENT = user_agent()
DEPRECATION_HEADER = 'X-KNMI-Deprecation'
DEPRECATION_FILE = 'knmi-afschaffing.json'   # in the data folder; written by both services, shown by /health


class KnmiError(RuntimeError):
    """An answer of the KNMI that is not 2xx; `code` is the HTTP status (429 = too many requests)."""

    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


def is_throttle(e: Exception) -> bool:
    """An error to wait after before asking again (fair use: 429 and 5xx with growing waits, and a lost connection)."""
    if isinstance(e, KnmiError):
        return e.code == 429 or (e.code or 0) >= 500
    return isinstance(e, (urllib.error.URLError, OSError, TimeoutError))


class OpenDataClient:
    def __init__(self, api_key: str, timeout: float = 60, deprecation_file: str | None = None):
        if not api_key:
            raise KnmiError('KNMI_API_KEY ontbreekt')
        self.key, self.timeout, self.deprecation_file = api_key, timeout, deprecation_file

    def _get(self, url: str, auth: bool = True) -> bytes:
        headers = {'User-Agent': USER_AGENT}
        if auth:
            headers['Authorization'] = self.key
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                if auth:
                    self._check_deprecation(url, r.headers)
                return r.read()
        except urllib.error.HTTPError as e:
            body = e.read()[:200].decode(errors='replace')
            raise KnmiError(f'{e.code} bij {url.split("?")[0]}: {body}', e.code) from e

    def _check_deprecation(self, url: str, headers) -> None:
        """The KNMI announces a dataset, API version or feature that goes away with the X-KNMI-Deprecation header.
        It goes to the log and, per dataset, into deprecation_file, which /health shows (both services write it)."""
        value = headers.get(DEPRECATION_HEADER) if headers is not None else None
        if not value:
            return
        path = urllib.parse.urlparse(url).path
        parts = path.split('/')
        key = '/'.join(parts[parts.index('datasets') + 1:parts.index('datasets') + 4:2]) if 'datasets' in parts else path
        log.warning('KNMI kondigt afschaffing aan voor %s: %s', key, value)
        if not self.deprecation_file:
            return
        try:
            seen = read_deprecations(self.deprecation_file)
            if seen.get(key, {}).get('value') == value:
                return
            seen[key] = {'value': value[:500], 'seen': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
            tmp = self.deprecation_file + '.part'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(seen, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.deprecation_file)
        except OSError as e:
            log.warning('afschaffing niet bewaard: %s', e)

    def _files_url(self, dataset: str, version: str) -> str:
        return f'{API}/datasets/{urllib.parse.quote(dataset)}/versions/{urllib.parse.quote(version)}/files'

    def latest(self, dataset: str, version: str, count: int = 1, suffix: str | None = None) -> list[str]:
        """Names of the newest files, newest first. suffix filters on the extension (warnings come as both
        .json and .xml); the listing is asked for a few more files to have enough after filtering."""
        q = urllib.parse.urlencode({'orderBy': 'created', 'sorting': 'desc', 'maxKeys': count * 4 if suffix else count})
        data = json.loads(self._get(f'{self._files_url(dataset, version)}?{q}'))
        names = [f['filename'] for f in data.get('files', [])]
        if suffix:
            names = [n for n in names if n.endswith(suffix)]
        return names[:count]

    def after(self, dataset: str, version: str, start_after: str, max_keys: int = 500) -> list[str]:
        """Names of the files after start_after, in name order (= time order for the KNMI file names). Used to fill
        in the history after a start (ingest.backfill)."""
        q = urllib.parse.urlencode({'startAfterFilename': start_after, 'maxKeys': max_keys})
        data = json.loads(self._get(f'{self._files_url(dataset, version)}?{q}'))
        return [f['filename'] for f in data.get('files', [])]

    def open_stream(self, dataset: str, version: str, filename: str, timeout: float = 120):
        """The file as a readable stream (for the HARMONIE tars of 1 to 2,3 GB, read straight from the download)."""
        meta = json.loads(self._get(f'{self._files_url(dataset, version)}/{urllib.parse.quote(filename)}/url'))
        url = meta.get('temporaryDownloadUrl')
        if not url:
            raise KnmiError(f'geen downloadadres voor {filename}: {meta}')
        return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': USER_AGENT}), timeout=timeout)

    def download(self, dataset: str, version: str, filename: str, target_dir: str) -> str:
        """Download to target_dir/filename (written to a temporary name first, then renamed)."""
        meta = json.loads(self._get(f'{self._files_url(dataset, version)}/{urllib.parse.quote(filename)}/url'))
        url = meta.get('temporaryDownloadUrl')
        if not url:
            raise KnmiError(f'geen downloadadres voor {filename}: {meta}')
        data = self._get(url, auth=False)
        os.makedirs(target_dir, exist_ok=True)
        if os.path.basename(filename) != filename:
            raise KnmiError(f'onverwachte bestandsnaam {filename!r}')
        final = os.path.join(target_dir, filename)
        fd, tmp = tempfile.mkstemp(dir=target_dir, prefix='.part-')
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.replace(tmp, final)
        return final


def read_deprecations(path: str | None) -> dict:
    """{dataset/version: {value, seen}} of what the KNMI said goes away; {} without a file."""
    if not path:
        return {}
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}
