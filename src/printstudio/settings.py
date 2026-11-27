import json
import os
from pathlib import Path
from datetime import datetime

class Settings:
    def __init__(self, demo=False, directory=None):
        self.directory = Path(directory or Path(os.getenv('APPDATA') or Path.home() / '.config') / ('PrintStudio-demo' if demo else 'PrintStudio'))
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / 'settings.json'
        self.data = {}
        try:
            value = json.loads(self.path.read_text(encoding='utf-8'))
            if isinstance(value, dict): self.data = value
        except (OSError, ValueError): pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding='utf-8')
        tmp.replace(self.path)

    def record(self, kind, detail):
        history = self.get('history', [])
        self.set('history', [{'date': datetime.now().isoformat(timespec='seconds'), 'kind': kind, 'detail': detail}] + history[:199])
