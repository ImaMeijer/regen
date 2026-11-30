"""Settings from the environment, optionally from backend/.env (never committed)."""
from __future__ import annotations

import os
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))


def load_dotenv(path: str) -> None:
    """KEY=value lines; existing environment variables win."""
    if not os.path.exists(path):
        return
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    api_key: str            # Open Data API (registered key in production; the public anonymous key for development)
    notify_key: str         # Notification Service (MQTT); empty = no live updates
    mqtt_client_id: str     # fixed per server, so missed messages are replayed after a reconnect (24 h)
    data_dir: str
    keep_files: int = 3     # newest files kept per dataset, so a restart has data before the first notification


def settings() -> Settings:
    load_dotenv(os.path.join(HERE, '..', '.env'))
    return Settings(
        api_key=os.environ.get('KNMI_API_KEY', ''),
        notify_key=os.environ.get('KNMI_NOTIFY_KEY', ''),
        mqtt_client_id=os.environ.get('KNMI_MQTT_CLIENT_ID', ''),
        data_dir=os.path.abspath(os.environ.get('REGEN_DATA_DIR', os.path.join(HERE, '..', 'data'))),
    )
