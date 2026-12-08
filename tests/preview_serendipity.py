"""Isolated UI fixture, using a synthetic live-check result; never user history."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from allusion import AllusionReport

fixture=Path('.allusion/map-ui-fixture').resolve()
server.ARCHIVE=fixture
folder=fixture/'synthetic-map-demo'
folder.mkdir(parents=True,exist_ok=True)
map_path=Path('.allusion/grounded-map-validation/synthetic-0.json')
if '--map' in sys.argv:
    index=sys.argv.index('--map');map_path=Path(sys.argv[index+1]);del sys.argv[index:index+2]
mapping=json.loads(map_path.read_text(encoding='utf-8'))
report=AllusionReport(topic=mapping['topic'],generated_at=mapping['generated_at'],query=mapping['problem'],
    sources=[],themes=[],niche_signals=[],mainstream_signals=[],allusions=[],observations=[],
    analytical_findings=[],cautions=['Synthetic UI validation report'],markdown='# Synthetic UI validation report')
server.save_serendipity('synthetic-map-demo',report,mapping)
server.main()
