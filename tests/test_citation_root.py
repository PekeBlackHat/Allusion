import unittest

from scholarly_acquisition import citation_trails


def bibliography(*pairs):
    works, edges = {}, []
    for pair in pairs:
        a,b = ['10.99999/'+s for s in pair]
        works.setdefault(a, dict(id=a, doi=a, identity='exact_doi', references=[]))['references'].append(b)
        edges.append(dict(source=a,target=b,relation='registry_reference'))
    return dict(works=works,citation_edges=edges)


class CitationTrails(unittest.TestCase):
    def test_return_is_local_to_one_chain(self):
        data = citation_trails(bibliography('xa','ab','bc','ca','db'))
        loops = [row for row in data['trails'] if row['loop']]
        self.assertEqual([[key[-1] for key in t['path']] for t in loops],[list('xabca')])

    def test_shared_sources_duplicates_and_candidates(self):
        for run in [bibliography('ab','cb','ab'), bibliography('aa'),bibliography('ab','ac','bd','cd')]:
            self.assertFalse(any(t['loop'] for t in citation_trails(run)['trails']))
        for key,value in [('identity','title_match'),('doi','wrong'),('references',[])]:
            run = bibliography('ab','ba')
            run['works']['10.99999/b'][key]=value
            self.assertFalse(any(t['loop'] for t in citation_trails(run)['trails']))
        run = bibliography('ab','ba')
        run['citation_edges'][1]['relation']='candidate'
        self.assertEqual(citation_trails(run)['trails'],[dict(path=['10.99999/a','10.99999/b'],loop=False)])
