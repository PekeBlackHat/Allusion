"""A single persistent data root, configurable for cloud volumes."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("ALLUSION_DATA_DIR", str(ROOT))).resolve()
ARCHIVE = DATA_ROOT / "research_archive"
ACCESS_PATH = DATA_ROOT / ".allusion" / "access.json"


def workspace_id(root=ROOT, data_root=DATA_ROOT):
    """Opaque local instance identity; never disclose paths in the health API."""
    from hashlib import sha256
    return sha256((str(root.resolve())+'\n'+str(data_root.resolve())).encode()).hexdigest()[:24]
