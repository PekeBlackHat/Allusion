import copy
import unittest
from unittest.mock import patch
import numpy as np
import server
import test_research_folders as fixtures
from test_serendipity import empty_report
from allusion import SourceDoc
from concordance import hunt, hunt_readiness, relationship_graph
from passage_index import PassageIndex, retrieve_from_leaf


def corpus(rows):
    contexts=[]
    for rid,text in rows:
        report=empty_report();report.topic='Flow resistance';report.query='How does channel pressure affect flow resistance?'
        report.search_queries=[report.query]
        report.sources=[SourceDoc(url='https://'+rid+'.example/paper',title=rid,domain=rid+'.example',status='ok',text=text)]
        contexts.append(dict(id=rid,report=report))
    return contexts


class RetrievalTests(unittest.TestCase):
    def test_readiness_matches_passage_index_without_hunting(self):
        a='Channel pressure increases flow resistance in the vessel. The experiment records the pressure and velocity of fluid passing through narrow channels.'
        b='Political pressure increases resistance to water legislation. Newspaper channels report the public transport debate and its economic effects.'
        rows=[('start',a), ('copy',a), ('empty','')]
        self.assertEqual(hunt_readiness(corpus(rows)), {'start':'target','copy':'seed','empty':'seed'})
        same_url=corpus(rows[:2])
        same_url[1]['report'].sources[0].url=same_url[0]['report'].sources[0].url
        self.assertEqual(hunt_readiness(same_url), {'start':'target','copy':'target'})
        folders = [{'report_ids':['start','other']},{'report_ids':['empty']}]
        both = corpus([('start',a),('other',b),('empty','')])
        self.assertEqual(hunt_readiness(both,folders)['start'], 'within')
        self.assertEqual(hunt_readiness(both,[{'report_ids':['start']},{'report_ids':['other']}])['start'], 'ready')
        # Eligibility says nothing about whether the unrelated pair will qualify.
        self.assertEqual(hunt_readiness(corpus(rows+[('other',b)])),
                         {'start':'ready','copy':'seed','empty':'seed','other':'ready'})

    def test_context_guard_rejects_shared_verb_with_unrelated_roles(self):
        contexts=corpus([('seed','Water pressure increases channel resistance. The narrow tube carries liquid through a porous ceramic membrane.'),
                         ('target','Political pressure increases resistance to water legislation. Newspaper channels report the public transport debate and its economic effects.')])
        # Give the ambiguous target moderately positive similarity, as real
        # embeddings do for this polysemy; lexical overlap alone cannot rescue it.
        encoder=lambda texts:np.array([[.65,(1-.65**2)**.5] if 'Political' in t else [1.,0.] for t in texts])
        matches,audit=retrieve_from_leaf(PassageIndex(contexts),'seed',contexts[0]['report'].query,encoder)
        self.assertEqual(matches,[]);self.assertGreater(audit['excluded'].get('ambiguous_context',0),0)

    def test_grounding_outside_graph_duplicate_exclusion_and_no_promotion(self):
        a='Channel pressure increases flow resistance in the vessel. The experiment records the pressure and velocity of fluid passing through narrow channels.'
        b='Channel pressure does not increase flow resistance in the vessel. These measurements distinguish the channel geometry from pressure effects on transport.'
        contexts=corpus([('seed',a),('target',b),('copy',a),('irrelevant','A medieval king commissioned a painting of a leopard for the chapel. The illuminated manuscript records an exchange of diplomatic gifts.')])
        index=PassageIndex(contexts)
        encoder=lambda texts:np.array([[0.,1.] if 'medieval king' in t else [1.,0.] for t in texts])
        matches,audit=retrieve_from_leaf(index,'seed',contexts[0]['report'].query,encoder)
        self.assertEqual({m['target']['title'] for m in matches},{'target'})
        self.assertGreater(audit['excluded'].get('copied_passage',0)+index.audit['skipped_duplicate_sources'],0)
        g=dict(scope=dict(reports={c['id']:{'topic':c['report'].topic} for c in contexts},folders=[dict(id='one',report_ids=['seed'],profile={}),dict(id='two',report_ids=['target','copy','irrelevant'])]),map={'bridges':[]})
        before=copy.deepcopy(g)
        result=hunt(g,contexts,dict(seed='seed',focus='',adventure='balanced'),encoder)
        self.assertEqual(len(result['bridges']),1);lead=result['bridges'][0]
        self.assertEqual(lead['novelty'],'new_passage_pair')
        self.assertEqual(lead['verification_status'],'unverified')
        self.assertEqual(lead['relation_diagnostic']['status'],'provisional_contradiction')
        self.assertEqual(lead['independence']['status'],'distinct_sources_unconfirmed')
        self.assertEqual(lead['category'],'across');self.assertEqual(result['audit']['graph_only_reports'],[])
        for passage in lead['evidence_pair']:
            source=next(c['report'].sources[0] for c in contexts if c['report'].sources[0].url==passage['url'])
            self.assertIn(passage['excerpt'],source.text);self.assertTrue(passage['provenance'])
        self.assertEqual(g,before)
        self.assertEqual(result['network_requests'],0)

    def test_empty_corpus_never_loads_model_or_fills_quotas(self):
        contexts=corpus([('seed','')]);g=dict(scope=dict(reports={'seed':{'topic':'Empty'}},folders=[dict(id='one',report_ids=['seed'],profile={})]))
        for mode in ('nearby','balanced','adventurous'):
            result=hunt(g,contexts,dict(seed='seed',focus='',adventure=mode),lambda t:self.fail('No model for empty text'))
            self.assertEqual(result['bridges'],[])


class HuntApiTests(unittest.TestCase):
    setUp=fixtures.FolderApiTests.setUp
    tearDown=fixtures.FolderApiTests.tearDown
    request=fixtures.FolderApiTests.request
    create=fixtures.FolderApiTests.create
    wait_job=fixtures.FolderApiTests.wait_job

    def prepare(self):
        ids=[self.create('One',['alpha']),self.create('Two',['beta'])]
        return self.request('/api/grafts',dict(action='prepare',folder_ids=ids))[1]

    def test_explicit_execution_cached_reuse_append_only_review_and_graph(self):
        g=self.prepare();payload=dict(action='hunt',graft_id=g['id'],seed='alpha')
        self.assertEqual(self.request('/api/grafts',payload)[0],400)
        for bad in ('private',[],None):
            self.assertEqual(self.request('/api/grafts',{**payload,'seed':bad,'approved':True})[0],400)
        result=dict(bridges=[dict(id='candidate',graft_origins=[['alpha'],['beta']],verification_status='unverified')])
        with patch.object(server,'hunt_graft',return_value=result) as run,patch.object(server,'AllusionAgent',side_effect=AssertionError('No research')):
            code,job=self.request('/api/grafts',{**payload,'approved':True});self.assertEqual(code,202)
            self.assertEqual(self.wait_job(job)['status'],'complete')
            code,cached=self.request('/api/grafts',{**payload,'approved':True});self.assertEqual(code,200);self.assertTrue(cached['cached']);self.assertEqual(run.call_count,1)
        store=server.graft_store();hid=job['hunt_id'];review=dict(action='review_hunt',graft_id=g['id'],hunt_id=hid,candidate_id='candidate',decision='kept_lead')
        receipt=dict(action='hunt_encounter',graft_id=g['id'],hunt_id=hid,candidate_ids=['candidate'],event='shown')
        self.assertEqual(self.request('/api/grafts',{**receipt,'candidate_ids':['other']})[0],400)
        self.assertEqual(self.request('/api/grafts',receipt)[0],200)
        replay=self.request('/api/grafts',dict(action='get_hunt',graft_id=g['id'],hunt_id=hid))[1]
        self.assertTrue(replay['discovery']['candidate']['shown'])
        self.assertFalse(replay['discovery']['candidate']['opened'])
        self.assertEqual(self.request('/api/grafts',review)[0],200)
        loaded=self.request('/api/grafts/'+g['id'])[1]
        self.assertIsNone(loaded['map']);self.assertEqual(loaded['graph']['edges'][0]['status'],'kept_lead')
        self.assertEqual(loaded['kept_hunt_branches'][0]['verification_status'],'unverified')
        self.request('/api/grafts',{**review,'decision':'dismissed'})
        self.assertEqual(self.request('/api/grafts/'+g['id'])[1]['graph']['edges'],[])
        self.assertEqual(len(store.hunt('local',g['id'],hid)['reviews']),2)
        self.assertEqual(store.get_graft('local',g['id']),g)
        for rid,raw in self.original.items():self.assertEqual((self.root/rid/'data.json').read_bytes(),raw)
        with self.assertRaises(FileNotFoundError):store.hunt('other',g['id'],hid)
        for invalid in (None,{},'unknown'):
            self.assertEqual(self.request('/api/grafts',dict(action='get_hunt',graft_id=g['id'],hunt_id=invalid))[0],404)

    def test_interruption_and_scope_change(self):
        g=self.prepare();store=server.graft_store();request=store.create_hunt('local',g,'alpha');store.resume_interrupted()
        self.assertEqual(store.hunt('local',g['id'],request['id'])['status'],'interrupted')
        def changed(*args,**kwargs):
            report=server.read_report('alpha');report.topic='Changed during hunt'
            (self.root/'alpha/data.json').write_text(report.model_dump_json(),encoding='utf-8')
            return dict(bridges=[])
        with patch.object(server,'hunt_graft',side_effect=changed):
            code,job=self.request('/api/grafts',dict(action='hunt',graft_id=g['id'],seed='alpha',approved=True))
            self.assertEqual(code,202);self.assertEqual(self.wait_job(job)['status'],'failed')
        self.assertEqual(store.hunt('local',g['id'],job['hunt_id'])['result'],None)
        self.assertEqual(self.request('/api/grafts',dict(action='hunt',graft_id=g['id'],seed='alpha',approved=True))[0],409)


class EmbeddingReuseTests(unittest.TestCase):
    def test_bounded_cache_order_duplicates_and_changed_text(self):
        import semantic_local as local
        from collections import OrderedDict
        from unittest.mock import Mock
        model=Mock();model.embed.side_effect=lambda texts,**kw:[[len(t),1.,0.] for t in texts]
        with patch.object(local,'_model',model),patch.object(local,'_vectors',OrderedDict()),patch.object(local,'_CACHE_LIMIT',2):
            first=local.embed(['alpha','beta','alpha'])
            second=local.embed(['beta','alpha'])
            np.testing.assert_allclose(first[[1,0]],second);self.assertEqual(model.embed.call_count,1)
            self.assertEqual(local.embed(['gamma','longer text','third']).shape,(3,3))
            self.assertEqual(len(local._vectors),2)
            local.embed(['changed text']);self.assertEqual(model.embed.call_count,3)
            self.assertTrue(all(isinstance(k,bytes) for k in local._vectors))


if __name__=='__main__':unittest.main()
