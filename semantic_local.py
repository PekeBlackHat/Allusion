"""CPU-only embeddings. Source text never goes to a model service."""
import os
import threading

from app_paths import DATA_ROOT

MODEL_NAME = 'BAAI/bge-small-en-v1.5'
_model = None
_lock = threading.Lock()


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
        vectors = np.array(list(_model.embed(texts, batch_size=16)), dtype='float32')
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)
