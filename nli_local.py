"""Pinned, local multilingual NLI. Scores are model outputs, never truth scores."""
import json
import os
import threading
import time
from app_paths import DATA_ROOT

MODEL='Xenova/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7'
REVISION='0864ced79bf1ef851bfaf9dd9de0aa54d735d9d0'
WEIGHTS='onnx/model.onnx'
CACHE_ID=MODEL+'@'+REVISION+':'+WEIGHTS+':paired-input-v2'
_session=None
_tokenizer=None
_labels=None
_lock=threading.Lock()
_progress={'phase':'not_loaded','message':'Evidence assessment is optional. First use downloads about 1.13 GB; ordinary searches do not need this model.'}
_retry_at=0


def status():
    return dict(_progress,download_bytes=1132500000,local=True,
                retry_after_seconds=max(0,round(_retry_at-time.monotonic())))


def prepare_model():
    global _session,_tokenizer,_labels,_progress,_retry_at
    if time.monotonic() < _retry_at:
        raise RuntimeError('Local evidence model setup is cooling down after a failure. Check the connection and available storage, then retry.')
    try:
        os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY','1')
        os.environ.setdefault('HF_HUB_DISABLE_XET','1')
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer
        import onnxruntime as ort
        ort.disable_telemetry_events()
        def file(name):
            global _progress
            _progress=dict(phase='preparing',message='Checking cached model files or downloading '+('evidence weights (~1.13 GB total).' if name==WEIGHTS else name+'.')+' Keep Allusion open; completed downloads are reused.')
            return hf_hub_download(MODEL,name,revision=REVISION,cache_dir=str(DATA_ROOT/'.allusion/models'),token=False)
        with open(file('config.json'),encoding='utf-8') as source:config=json.load(source)
        labels={int(k):v.lower() for k,v in config['id2label'].items()}
        if set(labels.values())!={'entailment','neutral','contradiction'}:raise RuntimeError('Unexpected local inference labels.')
        tokenizer=Tokenizer.from_file(file('tokenizer.json'))
        tokenizer.enable_truncation(max_length=512,strategy='only_first')
        tokenizer.enable_padding(pad_id=config.get('pad_token_id',0),pad_token='[PAD]')
        options=ort.SessionOptions();options.intra_op_num_threads=min(4,os.cpu_count() or 1);options.inter_op_num_threads=1
        weights=file(WEIGHTS)
        _progress=dict(phase='loading',message='Loading the local evidence model into memory. Validation used about 2 GB of process memory.')
        session=ort.InferenceSession(weights,sess_options=options,providers=['CPUExecutionProvider'])
        _session,_tokenizer,_labels=session,tokenizer,labels
        _retry_at=0;_progress=dict(phase='ready',message='Local evidence model ready. Machine assessments remain provisional.')
    except Exception:
        _retry_at=time.monotonic()+60
        _progress=dict(phase='unavailable',message='Evidence model setup could not finish. Check internet access and free storage, then retry after one minute. Saved sources are safe; ordinary search still works.')
        raise


def predict(pairs):
    global _session,_tokenizer,_labels
    import numpy as np
    with _lock:
        if _session is None:
            prepare_model()
        result=[]
        for start in range(0,len(pairs),4):
            batch=pairs[start:start+4]
            encoded=_tokenizer.encode_batch([(premise,claim) for premise,claim in batch])
            values={'input_ids':np.asarray([e.ids for e in encoded],dtype=np.int64),'attention_mask':np.asarray([e.attention_mask for e in encoded],dtype=np.int64),'token_type_ids':np.asarray([e.type_ids for e in encoded],dtype=np.int64)}
            logits=_session.run(None,{i.name:values[i.name] for i in _session.get_inputs()})[0]
            probabilities=np.exp(logits-logits.max(axis=-1,keepdims=True));probabilities/=probabilities.sum(axis=-1,keepdims=True)
            for i,row in enumerate(probabilities):
                result.append(dict(scores={_labels[j]:float(p) for j,p in enumerate(row)},truncated=bool(encoded[i].overflowing),model=MODEL,revision=REVISION,weights=WEIGHTS))
        return result
