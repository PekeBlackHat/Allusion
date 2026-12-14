import tempfile
import unittest
from pathlib import Path

from concordance import GraftStore


def passage(key, text, start=0):
    return dict(url=f'https://{key}.example/source', report_id=key,
                excerpt=text, provenance=dict(start=start, end=start+len(text), page=None))


class DiscoveryMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'local.sqlite'
        self.store = GraftStore(self.path)
        self.pair = [passage('a', 'Older measurements of rainfall'), passage('b', 'Sediment in lake cores')]

    def save(self, pair, owner='local', seed='a', extra=False, version='v1', shared=False):
        reports = {p['report_id']:dict(sources=[dict(identity=p['url'],version=version)]) for p in pair}
        folders = [dict(id=k,report_ids=[k]) for k in reports]
        if extra:
            reports['c'] = {}
            folders.append(dict(id='c', report_ids=['c']))
        g = self.store.create(owner, dict(folders=folders, reports=reports, version=version), '')
        h = self.store.create_hunt(owner, g, seed)
        targets = [pair[-1]['report_id']]
        if shared:
            targets.append(seed)
        h.update(status='complete', result=dict(bridges=[dict(id='lead-'+seed, category='beyond',
            target_report_ids=targets, evidence_pair=pair, verification_status='unverified')]))
        self.store.save_hunt(owner, h)
        return (owner, g['id'], h['id'])

    def state(self, key):
        return next(iter(self.store.hunt(*key)['discovery'].values()))

    def test_reverse_restart_and_account_isolation(self):
        first = self.save(self.pair)
        before = self.store.hunt(*first)
        self.assertEqual(self.state(first)['group'], 'cross')
        self.assertEqual(self.state(first)['group'], 'cross')  # reading the API is not exposure
        second = self.save(self.pair[::-1], seed='b', extra=True)
        self.store = GraftStore(self.path)
        m = self.state(second)
        self.assertEqual(m['group'], 'revisit')
        self.assertTrue(m['historical'])
        self.assertFalse(m['shown'] or m['opened'] or m['saved'])
        self.store.encounter(*first, ['lead-a'], 'shown')
        self.store.encounter(*first, ['lead-a'], 'shown')
        self.assertTrue(self.state(second)['shown'])
        self.assertFalse(self.state(second)['opened'])
        self.store.encounter(*first, ['lead-a'], 'opened')
        self.assertTrue(self.state(second)['opened'])
        self.assertFalse(self.state(second)['saved'])
        for decision in ['kept_lead','dismissed']:
            self.store.review_hunt(*first,'lead-a',decision)
        self.assertTrue(self.state(second)['saved'])
        self.assertEqual(self.store.hunt(*second)['reviews'], [])
        self.assertEqual(self.state(self.save(self.pair,owner='another'))['group'], 'cross')
        self.assertEqual(self.store.hunt(*first)['result'], before['result'])
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM hunt_encounters').fetchone()[0], 2)

    def test_locations_boundaries_and_revisions(self):
        self.save(self.pair)
        different = [self.pair[0],passage('b','Seasonal field observations',450)]
        m = self.state(self.save(different))
        self.assertTrue(m['familiar_sources'])
        self.assertEqual(m['group'],'cross')
        moved = [self.pair[0],passage('b','Sediment  in\nlake cores',98)]
        self.assertEqual(self.state(self.save(moved,version='v2'))['group'],'revisit')
        boundary = [self.pair[0],passage('b','Sediment in lake cores and ice',2)]
        self.assertEqual(self.state(self.save(boundary))['group'],'uncertain')
        changed = [self.pair[0],passage('b','A different source revision',5000)]
        self.assertEqual(self.state(self.save(changed,version='v3'))['group'],'uncertain')

    def test_same_snapshot_and_bad_events(self):
        key = self.save(self.pair,shared=True)
        self.assertEqual(self.state(key)['group'],'within')
        for ids, action in [(['lead-a','bad'],'shown'), (['lead-a'],'saved'), ([], 'opened')]:
            with self.assertRaises(ValueError):
                self.store.encounter(*key,ids,action)
        with self.assertRaises(FileNotFoundError):
            self.store.encounter('unrelated',*key[1:],['lead-a'],'opened')
        self.assertFalse(self.state(key)['shown'])
        self.store.encounter(*key,['lead-a'],'shown')
        self.store = GraftStore(self.path)
        m = self.state(key)
        self.assertEqual(m['group'],'revisit')
        self.assertFalse(m['historical'] or m['opened'] or m['saved'])
