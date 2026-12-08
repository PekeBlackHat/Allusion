"""Disposable UI preview; never reads or writes the personal archive."""
import os
from pathlib import Path
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with tempfile.TemporaryDirectory(prefix='allusion-source-preview-') as directory:
        os.environ['ALLUSION_DATA_DIR'] = directory
        import server
        server.folder_store().create('local', 'A history project')
        server.main()
