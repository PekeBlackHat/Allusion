"""Scoped, immutable Serendipity comparisons. Authoritative reports stay in place."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
import uuid

from research_folders import FolderStore, branch_name_key
from historical_sources import source_identity
from passage_index import PassageIndex, INDEX_VERSION, SEMANTIC_LIMIT, PAIR_LIMIT
from semantic_local import embed, MODEL_NAME
from hypothesis import attach
from passage_index import retrieve_from_leaf
from panther_memory import project as discovery_memory
from urllib.parse import urlparse
from collections import Counter

HUNT_VERSION = 2


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def capture_scope(store, owner, ids, read, profile, allowed=lambda rid: True):
    if not isinstance(ids, list) or not 2 <= len(ids) <= 8 or any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
        raise ValueError('Choose 2–8 distinct folders.')
    folders, contexts, reports = [], [], {}
    for fid in ids:
        folder = store.get(owner, fid)
        if not folder['report_ids']:
            raise ValueError('Each selected folder needs at least one saved investigation or source.')
        folders.append(dict(id=fid, name=folder['name'], report_ids=sorted(folder['report_ids']), profile=profile(fid)))
        for rid in folder['report_ids']:
            if not allowed(rid):
                raise FileNotFoundError('A selected report is unavailable.')
            if rid in reports:
                continue
            saved = read(rid)
            report, original = saved if isinstance(saved, tuple) else (saved, None)
            snapshot = original or report.model_dump()
            reports[rid] = dict(id=rid, topic=report.topic, search_directions=list(report.search_queries), version=digest(snapshot),
                sources=[dict(identity=source_identity(s.url), url=s.url, title=s.title,
                              version=digest(record)) for s, record in zip(report.sources, snapshot['sources'], strict=True)])
            contexts.append(dict(id=rid, report=report))
    if not 2 <= len(reports) <= 30:
        raise ValueError('Select folders containing 2–30 saved items in total. No items are silently omitted.')
    scope = dict(folders=folders, reports=reports)
    # Names are presentation metadata; a rename alone does not invalidate evidence.
    scope['version'] = digest(dict(folders=[{k:v for k,v in f.items() if k != 'name'} for f in folders], reports=reports))
    return scope, contexts


class GraftStore(FolderStore):
    def __init__(self, path):
        super().__init__(path)
        with self.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS grafts(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, created TEXT NOT NULL,
                value TEXT NOT NULL)''')
            db.execute('''CREATE TABLE IF NOT EXISTS graft_hunts(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, graft_id TEXT NOT NULL,
                created TEXT NOT NULL, value TEXT NOT NULL)''')
            db.execute('''CREATE TABLE IF NOT EXISTS graft_hunt_reviews(
                id INTEGER PRIMARY KEY, owner TEXT NOT NULL, hunt_id TEXT NOT NULL,
                candidate_id TEXT NOT NULL, created TEXT NOT NULL, decision TEXT NOT NULL)''')
            db.execute('''CREATE INDEX IF NOT EXISTS hunts_by_graft ON graft_hunts(owner,graft_id)''')
            db.execute('''CREATE TABLE IF NOT EXISTS hunt_encounters(
                owner TEXT NOT NULL, hunt_id TEXT NOT NULL, candidate_id TEXT NOT NULL,
                action TEXT NOT NULL CHECK(action IN ('shown','opened')), created TEXT NOT NULL,
                PRIMARY KEY(owner,hunt_id,candidate_id,action))''')

    def create(self, owner, scope, focus, parent=''):
        if not isinstance(focus, str) or len(focus.strip()) > 2000:
            raise ValueError('Use a comparison question of at most 2,000 characters.')
        if not isinstance(parent, str):
            raise ValueError('Choose a saved parent comparison.')
        if parent:
            self.get_graft(owner, parent)
        value = dict(id=uuid.uuid4().hex, created=datetime.now(timezone.utc).isoformat(), parent_id=parent,
                     status='draft', focus=focus.strip(), scope=scope, map=None, error='',
                     conditions=dict(mode='captured_evidence', model=MODEL_NAME, index_version=INDEX_VERSION,
                                     semantic_limit=SEMANTIC_LIMIT, pair_limit=PAIR_LIMIT, branch_limit=24,
                                     network_research=False, human_review='not_transferred'))
        with self.connect() as db:
            db.execute('INSERT INTO grafts VALUES(?,?,?,?)', (value['id'], owner, value['created'], json.dumps(value)))
        return value

    def get_graft(self, owner, gid):
        if not isinstance(gid, str) or not re.fullmatch(r'[a-f0-9]{32}', gid):
            raise FileNotFoundError('Comparison not found.')
        with self.connect() as db:
            row = db.execute('SELECT value FROM grafts WHERE owner=? AND id=?', (owner, gid)).fetchone()
        if not row:
            raise FileNotFoundError('Comparison not found.')
        return json.loads(row[0])

    def list_grafts(self, owner):
        with self.connect() as db:
            values = [json.loads(r[0]) for r in db.execute('SELECT value FROM grafts WHERE owner=? ORDER BY created DESC', (owner,))]
        return [dict(id=v['id'], created=v['created'], focus=v['focus'], parent_id=v['parent_id'], status=v['status'],
                     folders=[dict(id=f['id'], name=f['name']) for f in v['scope']['folders']]) for v in values]

    def save(self, owner, value, expected):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT value FROM grafts WHERE id=? AND owner=?', (value['id'], owner)).fetchone()
            if not row or json.loads(row[0])['status'] not in expected:
                raise RuntimeError('This comparison has changed. Reload it before continuing.')
            db.execute('UPDATE grafts SET value=? WHERE id=? AND owner=?', (json.dumps(value), value['id'], owner))

    def resume_interrupted(self):
        # Called once at server startup, never during ordinary reads.
        with self.connect() as db:
            for row in db.execute('SELECT id,value FROM grafts').fetchall():
                value = json.loads(row['value'])
                if value['status'] == 'running':
                    value.update(status='interrupted', error='The server stopped. Retry this captured scope explicitly.')
                    db.execute('UPDATE grafts SET value=? WHERE id=?', (json.dumps(value), row['id']))
            for row in db.execute('SELECT id,value FROM graft_hunts').fetchall():
                value=json.loads(row['value'])
                if value['status']=='running':
                    value.update(status='interrupted',error='The server stopped. Start a new hunt explicitly; this attempt is retained.')
                    db.execute('UPDATE graft_hunts SET value=? WHERE id=?',(json.dumps(value),row['id']))

    def create_hunt(self,owner,graft,seed,focus='',adventure='balanced'):
        if not isinstance(seed,str) or seed not in graft['scope']['reports']:raise ValueError('Choose a leaf in this graft.')
        if not isinstance(focus,str) or len(focus)>2000:raise ValueError('Use a hunt question of at most 2,000 characters.')
        if adventure not in ('nearby','balanced','adventurous'):raise ValueError('Choose a discovery balance.')
        value=dict(id=uuid.uuid4().hex,graft_id=graft['id'],seed=seed,focus=focus.strip(),adventure=adventure,
                   created=datetime.now(timezone.utc).isoformat(),scope_version=graft['scope']['version'],
                   status='running',result=None,error='',algorithm_version=HUNT_VERSION)
        with self.connect() as db:db.execute('INSERT INTO graft_hunts VALUES(?,?,?,?,?)',(value['id'],owner,graft['id'],value['created'],json.dumps(value)))
        return value

    def hunts(self,owner,gid):
        with self.connect() as db:rows=db.execute('SELECT value FROM graft_hunts WHERE owner=? AND graft_id=? ORDER BY created DESC',(owner,gid)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def _read_hunt(self,db,owner,gid,hid):
        if not isinstance(hid,str) or not re.fullmatch(r'[a-f0-9]{32}',hid):raise FileNotFoundError('Hunt not found.')
        row=db.execute('SELECT value FROM graft_hunts WHERE owner=? AND graft_id=? AND id=?',(owner,gid,hid)).fetchone()
        if not row:raise FileNotFoundError('Hunt not found.')
        return json.loads(row[0])

    def hunt(self,owner,gid,hid):
        with self.connect() as db:
            db.execute('BEGIN')
            value=self._read_hunt(db,owner,gid,hid)
            if value['status']=='complete':
                scope=json.loads(db.execute('SELECT value FROM grafts WHERE owner=? AND id=?',(owner,gid)).fetchone()[0])['scope']
                value['discovery']=discovery_memory(db,owner,scope,value)
            value['reviews']=self.hunt_reviews(owner,hid)
            return value

    def encounter(self,owner,gid,hid,cids,action):
        if (action not in ('shown','opened') or not isinstance(cids,list) or not 1<=len(cids)<=24
                or not all(isinstance(cid,str) for cid in cids)):
            raise ValueError('Invalid Hunt encounter.')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            h=self._read_hunt(db,owner,gid,hid)
            if h['status']!='complete' or not set(cids)<={b['id'] for b in h['result']['bridges']}:
                raise ValueError('Choose candidates from this completed Hunt.')
            now=datetime.now(timezone.utc).isoformat()
            db.executemany('INSERT OR IGNORE INTO hunt_encounters VALUES(?,?,?,?,?)',
                           [(owner,hid,cid,action,now) for cid in cids])
        return {'recorded':True}

    def save_hunt(self,owner,value):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT value FROM graft_hunts WHERE owner=? AND id=?',(owner,value['id'])).fetchone()
            if not row or json.loads(row[0])['status']!='running':raise RuntimeError('Hunt is no longer running.')
            db.execute('UPDATE graft_hunts SET value=? WHERE owner=? AND id=?',(json.dumps(value),owner,value['id']))

    def hunt_reviews(self,owner,hid):
        with self.connect() as db:rows=db.execute('SELECT candidate_id,decision,created FROM graft_hunt_reviews WHERE owner=? AND hunt_id=? ORDER BY id',(owner,hid)).fetchall()
        return [dict(r) for r in rows]

    def review_hunt(self,owner,gid,hid,cid,decision):
        value=self.hunt(owner,gid,hid)
        if value['status']!='complete' or not any(c['id']==cid for c in value['result']['bridges']):raise ValueError('Choose a completed hunt candidate.')
        if decision not in ('kept_lead','dismissed','unreviewed'):raise ValueError('Choose keep as lead, dismiss, or clear decision.')
        with self.connect() as db:db.execute('INSERT INTO graft_hunt_reviews(owner,hunt_id,candidate_id,created,decision) VALUES(?,?,?,?,?)',
            (owner,hid,cid,datetime.now(timezone.utc).isoformat(),decision))
        return self.hunt(owner,gid,hid)

    def kept_hunt_branches(self,owner,gid):
        kept={}
        # Later review events override earlier decisions across repeat hunts of
        # the same stable passage pair; snapshots themselves remain immutable.
        with self.connect() as db:
            rows=db.execute('SELECT h.value,r.candidate_id,r.decision,r.created FROM graft_hunt_reviews r JOIN graft_hunts h ON h.id=r.hunt_id AND h.owner=r.owner WHERE r.owner=? AND h.graft_id=? ORDER BY r.id',(owner,gid)).fetchall()
        for row in rows:
            candidate=next((b for b in (json.loads(row['value']).get('result') or {}).get('bridges',[]) if b['id']==row['candidate_id']),None)
            if candidate and row['decision']=='kept_lead':kept[candidate['id']]={**candidate,'human_review':dict(decision='kept_lead',created=row['created']), 'verification_status':'unverified'}
            else:kept.pop(row['candidate_id'],None)
        return list(kept.values())


def compare(value, contexts, encoder=embed, progress=lambda message: None):
    """No source retrieval. Reuse the production passage and hypothesis checks."""
    index = PassageIndex(contexts, value['focus'])
    ownership = {r:f['id'] for f in value['scope']['folders'] for r in f['report_ids']}
    source_reports = {}
    for rid, report in value['scope']['reports'].items():
        for source in report['sources']:
            source_reports.setdefault(source['identity'], set()).add(rid)
    def cross_folder(branch):
        origins = [source_reports.get(source_identity(p.get('url', '')), set()) for p in branch.get('evidence_pair', [])]
        return len(origins) == 2 and any(ownership[a] != ownership[b] for a in origins[0] for b in origins[1])
    connections = [b for b in index.connections(encoder, progress, limit=PAIR_LIMIT) if cross_folder(b)]
    mapping = dict(version=1, grounding_version=2, topic='Living Concordance', problem=value['focus'],
        generated_at=datetime.now(timezone.utc).isoformat(), model=MODEL_NAME,
        mechanisms=[], translations=[], bridges=[], negative_results=[], queries=[], warnings=[], audit={},
        scope='Proposed associations in captured evidence. Similarity is not agreement, causation, or verification.')
    mapping = index.attach(mapping, connections)
    # A cross-folder comparison must not relabel within-folder pairs as grafts.
    kept = []
    for branch in mapping['bridges']:
        pair = branch.get('evidence_pair', [])
        origins = [sorted(source_reports.get(source_identity(p.get('url', '')), set())) for p in pair]
        if len(origins) != 2 or not any(ownership[a] != ownership[b] for a in origins[0] for b in origins[1]):
            continue
        branch['graft_origins'] = origins
        branch['id'] = 'graft-' + digest([branch_name_key(branch), pair])[:24]
        kept.append(branch)
    mapping['audit']['within_folder_omitted'] = len(mapping['bridges']) - len(kept)
    mapping['bridges'] = kept
    mapping['audit']['cross_folder_connections'] = len(kept)
    mapping['warnings'].append('Only captured text was compared. No new sources were searched. Original project constraints remain separate; human judgments were not transferred.')
    mapping['collection'] = dict(id=value['id'], name='Graft', report_ids=list(value['scope']['reports']))
    return attach(mapping, [s for c in contexts for s in c['report'].sources], dict(question=value['focus']))


def relationship_graph(value):
    """A view of existing map edges, never a second evidence store."""
    nodes = {rid:dict(id=rid, topic=r['topic']) for rid,r in value['scope']['reports'].items()}
    ownership = {r:f['id'] for f in value['scope']['folders'] for r in f['report_ids']}
    edges = []
    for branch in (value.get('map') or {}).get('bridges', []) + value.get('kept_hunt_branches',[]):
        origins = branch.get('graft_origins', [])
        if len(origins) == 2:
            edges += [dict(a=a, b=b, branch_id=branch['id'], status='kept_lead' if branch.get('human_review') else 'proposed') for a in origins[0] for b in origins[1]
                      if a in nodes and b in nodes and a != b and (branch.get('human_review') or ownership.get(a) != ownership.get(b))]
    return dict(nodes=list(nodes.values()), edges=edges)


def illuminate(graph, seed, steps=3):
    """Bounded, degree-normalized relevance diffusion. Not evidence confidence."""
    adjacency = {n['id']:set() for n in graph['nodes']}
    for e in graph['edges']:
        if e['a'] in adjacency and e['b'] in adjacency:
            adjacency[e['a']].add(e['b']); adjacency[e['b']].add(e['a'])
    if not isinstance(seed, str) or seed not in adjacency:
        raise ValueError('Choose an investigation in this comparison.')
    scores = {n:float(n == seed) for n in adjacency}
    for _ in range(min(5, max(1, steps))):
        result = {n:.35*float(n == seed) for n in adjacency}
        for n, score in scores.items():
            for target in adjacency[n] or {n}:
                result[target] += .65*score/max(1, len(adjacency[n]))
        scores = result
    return dict(seed=seed, scores=scores, meaning='Associative navigation relevance, not probability of truth.')


def hunt_readiness(contexts, folders=None):
    """Use the Hunt's exact passage and capture rules without running discovery."""
    index = PassageIndex(contexts)
    eligible = {p['key'] for p in index.records if index.eligible(p)}
    membership = [set(index.docs[key]['reports']) for key in eligible]
    result = {}
    for context in contexts:
        seed = context['id']
        if not any(seed in ids for ids in membership):
            result[seed] = 'seed'
            continue
        # A different report can still be in the same folder. Preserve local
        # comparisons without advertising a cross-folder search in that case.
        targets = {rid for ids in membership if seed not in ids for rid in ids}
        if not targets:
            result[seed] = 'target'
        elif folders and not any(seed not in f['report_ids'] and targets.intersection(f['report_ids'])
                                 for f in folders):
            result[seed] = 'within'
        else:
            result[seed] = 'ready'
    return result


def hunt(value, contexts, request, encoder=embed, progress=lambda message:None):
    """An evidence retrieval view of the same corpus, not a separate research engine."""
    from hypothesis import propositions, sentences, assess
    from source_quality import curate
    seed=request['seed'];report=next(c['report'] for c in contexts if c['id']==seed)
    folder=next(f for f in value['scope']['folders'] if seed in f['report_ids'])
    question=request['focus'] or ' '.join(report.search_queries[:3]) or report.query or report.topic
    question=question[:3000]
    index=PassageIndex(contexts)
    matches,audit=retrieve_from_leaf(index,seed,question,encoder,progress,folder.get('profile',{}).get('aliases',[]))
    graph=relationship_graph(value);activation=illuminate(graph,seed)['scores']
    existing=(value.get('map') or {}).get('bridges',[])+value.get('kept_hunt_branches',[])
    def pair_key(pair):return tuple(sorted(source_identity(p.get('url','')) for p in pair))
    known_pairs={pair_key(b.get('evidence_pair',[])) for b in existing}
    known_quotes={tuple(sorted(p.get('excerpt','') for p in b.get('evidence_pair',[]))) for b in existing}
    candidates=[];source_counts=Counter();duplicates=0
    for match in matches:
        a,b=match['anchor'],match['target'];target_ids=index.docs[b['key']]['reports']
        # Deduplicate sources before category allocation. Repeated passages cannot
        # masquerade as several discoveries or independent witnesses.
        if source_counts[b['key']]:duplicates+=1;continue
        source_counts[b['key']]+=1
        pair=[index.public(a),index.public(b)]
        for p,r in zip(pair,(a,b)):p['report_ids']=list(index.docs[r['key']]['reports'])
        shared_folder=any(r in folder['report_ids'] for r in target_ids)
        distant=match['semantic']<.73 and match['lexical']<.28 and bool(match['mechanisms'])
        category='beyond' if distant else 'nearby' if shared_folder else 'across'
        clauses=propositions(b['excerpt'])
        clause=max(clauses,key=lambda p:len(set(p['subject_terms']+p['object_terms'])&set(match['common'])))['quote'] if clauses else (sentences(b['excerpt']) or [b['excerpt']])[0]
        snippet=clause if len(clause)<=110 else clause[:107].rsplit(' ',1)[0]+'…'
        anchor_clause=(sentences(a['excerpt']) or [a['excerpt']])[0]
        anchor_snippet=anchor_clause if len(anchor_clause)<=150 else anchor_clause[:147].rsplit(' ',1)[0]+'…'
        direction='Examine “'+snippet+'”'
        same_host=urlparse(a['url']).hostname==urlparse(b['url']).hostname
        independence=dict(status='same_publisher_unconfirmed' if same_host else 'distinct_sources_unconfirmed',
            basis='Different canonical source identities; exact and substantial text copies excluded. Different sites do not prove independent authorship or evidence.')
        graph_score=max((activation.get(r,0) for r in target_ids),default=0)
        candidate=dict(id='hunt-'+digest([seed,a['id'],b['id']])[:24],title=b['title'],url=b['url'],excerpt=b['excerpt'],
            source_anchor=pair[0],evidence_pair=pair,provenance=b['provenance'],direction=direction,mechanism=direction,
            source_role=b['source_role'],supplied_source=b['supplied_source'],field='',question='How does “'+snippet+'” compare with the originating passage, “'+anchor_snippet+'”? Identify whether the resemblance explains something, challenges an interpretation, or is only verbal. What source evidence would distinguish these possibilities?',
            originating_leaf=seed,target_report_ids=target_ids,graft_origins=[[seed],target_ids],
            category=category,category_basis='Distance is a lexical/semantic proxy and folder membership, not a verified disciplinary classification.',
            novelty='known_passage_pair' if tuple(sorted(p['excerpt'] for p in pair)) in known_quotes else 'new_passage_pair',
            known_source_pair=pair_key(pair) in known_pairs,independence=independence,
            retrieval=dict(score=round(match['score'],5),semantic=round(match['semantic'],5),lexical=round(match['lexical'],5),
                           question_similarity=round(match['question_similarity'],5),shared_mechanisms=match['mechanisms'],shared_role_concepts=match.get('role_context',0),graph_relevance=round(graph_score,5)),
            why='The originating passage says “'+anchor_snippet+'”. The target passage adds “'+snippet+'”. '+('Their parsed relation families overlap ('+', '.join(match['mechanisms'])+'); test whether the entities and conditions actually align.' if match['mechanisms'] else 'Their contextual resemblance suggests a comparison; no shared causal mechanism has been established.'),
            connection_claim='A candidate for comparison, not evidence that the two sources agree or share a causal mechanism.',
            boundary='Different entities, conditions or periods may explain the resemblance. Common upstream evidence remains possible. No contradiction or support is established by retrieval.',
            evidence_tier='tentative',match_type='passage_context',discovery_route='corpus_hunt',evidence_origin='Saved source passage',
            similarity=round(match['semantic'],5),source_similarity=round(match['semantic'],5),query_similarity=round(match['question_similarity'],5),
            coverage=dict(status=index.docs[b['key']]['doc'].status,**index.docs[b['key']]['doc'].extraction),
            verification_status='unverified',human_review_status='not_reviewed',grounding_version=3,new_to_folder=False)
        # Existing conservative role/polarity checks are diagnostic, not a vote
        # to accept a lead. Keep the inspected target limited to this passage.
        candidate['relation_diagnostic']=assess(a['excerpt'],index.docs[b['key']]['doc'].model_copy(update={'text':b['excerpt']}),
            folder.get('profile',{}).get('aliases',[]),match['semantic'],independence)
        candidates.append(candidate)
    candidates,quality=curate(candidates,question,[d['doc'] for d in index.docs.values()])
    # Soft category preferences: empty categories lend their slots to other
    # qualifying candidates; no threshold is relaxed to fill a visual quota.
    patterns={'nearby':['nearby']*7+['across']*2+['beyond'], 'balanced':['nearby']*5+['across']*3+['beyond']*2,
              'adventurous':['nearby']*3+['across']*3+['beyond']*4}
    chosen=[];report_counts=Counter();remaining=list(candidates)
    for category in patterns[request['adventure']]:
        eligible=[b for b in remaining if max((report_counts[r] for r in b['target_report_ids']),default=0)<3]
        available=[b for b in eligible if b['category']==category] or eligible
        if not available:break
        best=available[0];chosen.append(best);remaining.remove(best)
        report_counts.update(best['target_report_ids'])
    result=dict(version=1,bridges=chosen,question=question,seed=seed,network_requests=0,quality_review=quality,passage_index={**index.audit,**audit,'coverage':index.coverage},
        audit=dict(considered=len(matches),unique_source_candidates=len(candidates),duplicate_targets_omitted=duplicates,
                   categories=dict(Counter(b['category'] for b in chosen)),new_passage_pairs=sum(b['novelty']=='new_passage_pair' for b in chosen),
                   graph_only_reports=[k for k,v in activation.items() if k!=seed and v>0],
                   retrieval_ranking=[b['id'] for b in candidates[:20]],
                   graph_assisted_ranking=[b['id'] for b in sorted(candidates,key=lambda b:-(b['retrieval']['score']+.02*b['retrieval']['graph_relevance']))[:20]],
                   graph_bonus_applied=False),warnings=['These are research leads in captured evidence, not newly acquired sources or verified discoveries.','Category proportions are preferences, not quotas. Disciplinary distance and independent evidence require review.'])
    # The existing hypothesis builder retains its quotation, entity and relation
    # requirements; hunt retrieval does not promote a hypothesis to verified.
    return attach(result,[d['doc'] for d in index.docs.values()],folder.get('profile',{}))
