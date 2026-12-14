"""CPU-only embeddings. Source text never goes to a model service."""
import os
import threading
from collections import OrderedDict
from hashlib import sha256

from app_paths import DATA_ROOT

MODEL_NAME = 'BAAI/bge-small-en-v1.5'
_model = None
_lock = threading.Lock()
_vectors = OrderedDict()
_CACHE_LIMIT = 8192  # About 12 MiB of vectors; no source text or disk persistence.


def embed(texts):
    global _model
    with _lock:
        if _model is None:
            os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY', '1')
            os.environ.setdefault('TOKENIZERS_PARALLELISM', 'false')
            try:
                import onnxruntime
                onnxruntime.disable_telemetry_events()
                from fastembed import TextEmbedding
                _model = TextEmbedding(model_name=MODEL_NAME,
                    cache_dir=str(DATA_ROOT / '.allusion' / 'models'),
                    threads=min(4, os.cpu_count() or 1), providers=['CPUExecutionProvider'])
            except Exception as exc:
                raise RuntimeError('The local semantic model could not load. Run Start Allusion to install dependencies; the first map also needs internet to download the model. Your regular research remains available.') from exc
        import numpy as np
        texts=list(texts)
        if not texts:return np.empty((0,384),dtype='float32')
        keys=[sha256((MODEL_NAME+'\0'+t).encode('utf-8')).digest() for t in texts]
        missing={key:t for key,t in zip(keys,texts) if key not in _vectors}
        # Keep requested vectors separately so a call larger than the LRU still
        # returns every embedding, in input order, including repeated passages.
        found={key:_vectors[key] for key in keys if key in _vectors}
        if missing:
            computed=np.array(list(_model.embed(list(missing.values()),batch_size=16)),dtype='float32')
            computed=computed/np.maximum(np.linalg.norm(computed,axis=1,keepdims=True),1e-9)
            found.update(zip(missing,computed))
        for key in keys:
            _vectors[key]=found[key];_vectors.move_to_end(key)
            while len(_vectors)>_CACHE_LIMIT:_vectors.popitem(last=False)
        return np.array([found[key] for key in keys],dtype='float32')
