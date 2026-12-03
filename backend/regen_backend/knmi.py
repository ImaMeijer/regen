"""Client for the KNMI Data Platform Open Data API (https://developer.dataplatform.knmi.nl/open-data-api).

The key stays on the server (KNMI fair use: never in an app). New files arrive through the notification service
(see ingest.py); this client lists the newest file once at start-up and downloads files by name."""
from __future__ import annotations

import json
import os
import tempfile
import urllib.error
import urllib.parse
import urllib.request

API = 'https://api.dataplatform.knmi.nl/open-data/v1'
USER_AGENT = 'regen-backend/0.1 (+https://github.com/ImaMeijer/regen)'


class KnmiError(RuntimeError):
    pass


class OpenDataClient:
    def __init__(self, api_key: str, timeout: float = 60):
        if not api_key:
            raise KnmiError('KNMI_API_KEY ontbreekt')
        self.key, self.timeout = api_key, timeout

    def _get(self, url: str, auth: bool = True) -> bytes:
        headers = {'User-Agent': USER_AGENT}
        if auth:
            headers['Authorization'] = self.key
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            body = e.read()[:200].decode(errors='replace')
            raise KnmiError(f'{e.code} bij {url.split("?")[0]}: {body}') from e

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
