"""Disposable folder UI fixture. Synthetic sources, mocked retrieval, no user data."""
from pathlib import Path
import sys
import tempfile
import uuid
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from allusion import AllusionReport, SourceDoc
from serendipity import discover

def local_map(report,problem='',progress=None,**kwargs):
    class Agent:
        def fetch_text(self,hit): raise AssertionError('This preview must not use the network')
    return discover(report,problem,progress,encoder=lambda texts:np.array([[1.,0.] for _ in texts]),
                    search=lambda params:{'results':[]},web_search=False,agent=Agent(),**kwargs)

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='allusion-folders-preview-') as root:
        server.ARCHIVE=Path(root);server.discover_serendipity=local_map
        topics=[('micro','Microfluidic channel pressure loss','Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.'),
                ('plants','Plant vascular fluid transport','Plant vascular fluid transport depends on hydraulic resistance that governs pressure gradients in narrow channels inside living organisms.'),
                ('archives','Letters carried between medieval cities','Letters between medieval cities document messenger routes and the custody of municipal correspondence.'),
                ('music','Music copied in medieval manuscripts','Medieval music manuscripts record the transmission of notational practices between monastic communities.')]
        for key,topic,passage in topics:
            folder=server.ARCHIVE/key;folder.mkdir()
            report=AllusionReport(topic=topic,generated_at='2026-10-25T12:00:00',query=topic,
                sources=[SourceDoc(title=topic,url='https://'+key+'.example/paper',domain=key+'.example',text=passage)],
                themes=[],niche_signals=[],mainstream_signals=[],allusions=[],observations=[],analytical_findings=[],
                cautions=['Synthetic UI test; not real research evidence.'],markdown='# '+topic)
            (folder/'data.json').write_text(report.model_dump_json(),encoding='utf-8')
        server.folder_store().create('local','Manuscript trails',['archives','music'])
        server.folder_store().create('local','Water through living systems',['micro'])
        def fixture_research(self,topic,**kwargs):
            # The UI test submits this known question; unknown inputs must never
            # silently turn into synthetic evidence for a different question.
            if topic!='Plant vascular fluid transport': raise ValueError('Use the preview fixture question')
            return server.read_report('plants')
        def fixture_save(report,topic):
            folder=server.ARCHIVE/('query-'+uuid.uuid4().hex);folder.mkdir()
            (folder/'data.json').write_text(report.model_dump_json(),encoding='utf-8')
            return folder/'report.md'
        server.AllusionAgent.explore=fixture_research;server.save_report=fixture_save
        server.main()
