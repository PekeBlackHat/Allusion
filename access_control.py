"""Persistent, revocable access to the hosted research service (not remote device control)."""
import argparse
import hashlib
import hmac
import json
import secrets
import threading
from pathlib import Path
from app_paths import ACCESS_PATH
from history_store import HistoryStore

DEFAULT_PATH = ACCESS_PATH


def digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AccessStore:
    def __init__(self, path=DEFAULT_PATH):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.data = json.loads(self.path.read_text(encoding="utf-8"))
        self.history = HistoryStore(self.path.with_name("history.sqlite3"))

    @classmethod
    def initialize(cls, path=DEFAULT_PATH):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        token = secrets.token_urlsafe(32)
        with path.open("x", encoding="utf-8") as stream:
            json.dump({"admin_hash": digest(token), "disabled": False, "keys": {}, "reports": {}}, stream)
        return cls(path), token

    def save(self):
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def is_admin(self, token):
        with self.lock:
            return hmac.compare_digest(self.data["admin_hash"], digest(token))

    def identify(self, token):
        with self.lock:
            if self.data["disabled"]:
                return None
            hashed = digest(token)
            for key_id, record in self.data["keys"].items():
                if not record["revoked"] and not record.get("blocked", False) and hmac.compare_digest(record["hash"], hashed):
                    return key_id
            return None

    def active(self, key_id):
        with self.lock:
            key = self.data["keys"].get(key_id)
            return bool(key and not key["revoked"] and not key.get("blocked", False) and not self.data["disabled"])

    def issue(self, label):
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 80:
            raise ValueError("Enter a recipient label between 1 and 80 characters.")
        token, key_id = secrets.token_urlsafe(32), secrets.token_hex(8)
        with self.lock:
            self.data["keys"][key_id] = {"label": label.strip(), "hash": digest(token), "revoked": False}
            self.save()
        return {"id": key_id, "token": token, "label": label.strip()}

    def revoke(self, key_id):
        with self.lock:
            if key_id not in self.data["keys"]:
                raise ValueError("Unknown access key.")
            self.data["keys"][key_id]["revoked"] = True
            self.save()

    def set_disabled(self, value):
        if type(value) is not bool:
            raise ValueError("Disabled must be true or false.")
        with self.lock:
            self.data["disabled"] = value
            self.save()

    def set_blocked(self, key_id, value):
        if type(value) is not bool:
            raise ValueError("Blocked must be true or false.")
        with self.lock:
            if key_id not in self.data["keys"]:
                raise ValueError("Unknown access key.")
            if self.data["keys"][key_id]["revoked"]:
                raise ValueError("A revoked key cannot be restored. Issue a new key instead.")
            self.data["keys"][key_id]["blocked"] = value
            self.save()

    def shared_report(self, report_id):
        with self.lock:
            return report_id in self.data["reports"]

    def attach_report(self, report_id, key_id):
        with self.lock:
            self.data["reports"][report_id] = key_id
            self.save()

    def owns_report(self, report_id, key_id):
        with self.lock:
            return self.data["reports"].get(report_id) == key_id

    def summary(self):
        with self.lock:
            return {"disabled": self.data["disabled"], "keys": [
                {"id": key, "label": value["label"], "revoked": value["revoked"], "blocked": value.get("blocked", False)}
                for key, value in self.data["keys"].items()]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init"])
    parser.parse_args()
    try:
        _, token = AccessStore.initialize()
        print("Owner key (shown once; keep private):\n" + token)
        print("Open /admin on your shared server to issue or revoke recipient keys.")
    except FileExistsError:
        parser.error("Access controls are already initialized. Your existing owner key is unchanged.")
