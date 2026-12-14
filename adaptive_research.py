"""Bounded, resumable discovery. Plans are heuristics, documents are untrusted data."""
from copy import deepcopy
from hashlib import sha256
import json
import time
import uuid
from urllib.parse import urlsplit

from allusion import AllusionReport, SearchResult, SourceDoc
from historical_sources import source_identity, assess_source
from investigation import now, search_plan, string
from passage_index import PassageIndex
from research_folders import FolderStore
from research_retrieval import words, identifiers, lexical_rows, query_terms, alias_queries
from search_intent import research_outline
from research_trails import ResearchMemory, branch_memory

PROFILES = {
    'rapid':dict(searches=3,reads=8,hops=0,seconds=180),
    'structured':dict(searches=6,reads=18,hops=1,seconds=420),
    'deep':dict(searches=12,reads=36,hops=2,seconds=900),
    'extensive':dict(searches=20,reads=60,hops=3,seconds=1800),
}
TASK_LIMIT=120
INSTANCE=uuid.uuid4().hex


def options(data):
    name=data.get('depth','structured')
    if not isinstance(name,str) or name not in PROFILES: raise ValueError('Choose a research depth.')
    limits=dict(PROFILES[name])
    for key,maximum in PROFILES['extensive'].items():
        value=data.get(key,limits[key])
        if type(value) is not int or not (0 if key=='hops' else 1)<=value<=maximum:
            raise ValueError(f'Choose {key} within the supported budget (maximum {maximum}).')
        limits[key]=value
    auto=data.get('automatic',False)
    if type(auto) is not bool: raise ValueError('Choose whether to follow new directions automatically.')
    focus=data.get('source_focus','all')
    if focus not in ('all','primary','secondary'): raise ValueError('Choose valid source preferences.')
    metadata=data.get('metadata_requests',16)
    if type(metadata) is not int or not 1<=metadata<=40:raise ValueError('Choose 1–40 scholarly metadata requests.')
    return dict(depth=name,automatic=auto,source_focus=focus,metadata_requests=metadata,**limits)


def query_key(query):
    return ' '.join(query.casefold().split())


def research_basis(state):
    return sha256(json.dumps(dict(profile=state['profile'],claims=state['claims']),sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def task(kind,query,reason,priority=5,claim_id='',parent='',depth=0,url='',origin=None,status='ready'):
    identity=('url:'+source_identity(url)) if url else ('query:'+query_key(query))
    return dict(id=sha256(identity.encode()).hexdigest()[:20],kind=kind,query=query[:2000],reason=reason,
                priority=priority,claim_id=claim_id,parent=parent,depth=depth,url=url,origin=origin,
                status=status,attempts=0,new_sources=0,log=[])


def plan(state,contexts,settings):
    question=state['profile']['question'].strip()
    claims=[c for c in state['claims'] if not c.get('archived')]
    if not question and claims: question=claims[0]['text']
    if not question: raise ValueError('Save a governing question or add a claim before planning research.')
    tasks=[]
    def add(t):
        if len(tasks)<TASK_LIMIT and not any(x['id']==t['id'] for x in tasks): tasks.append(t)
    add(task('objective',question,'Establish accessible evidence for the project objective.',8))
    outline=research_outline(question)
    if not claims:
        for direction in outline['directions']:
            add(task(direction['kind'],direction['query'],direction['reason'],6))
        for query in alias_queries(question,state['profile'].get('aliases',[])):
            add(task('vocabulary',query,'Use an equivalent explicitly supplied in your research compass; this is not an automatic translation.',7,status='proposed'))
    for c in claims:
        stances={e['stance'] for e in c['evidence']}
        completed={s['direction'] for s in c['searches']}
        for p in search_plan(c,state['profile']):
            kind=p['direction']
            gap=(kind=='evidence' and 'supports' not in stances) or (kind=='challenge' and 'challenges' not in stances)
            if kind in completed and not gap: continue
            add(task(kind,p['query'],('Missing '+('supporting' if kind=='evidence' else 'challenging')+' evidence in this project.' if gap else 'Test '+kind+' for this claim; no conclusion is inferred from the search.'),10 if gap else 6,c['id']))
        mechanism=[v for k,v in c.get('mechanism',{}).items() if k not in ('agent','recipient') and v]
        if len(mechanism)>=2:
            add(task('mechanism',' '.join(mechanism[:3])+' methods comparison','Search the researcher-defined process beyond the original subject vocabulary.',7,c['id']))
    # Existing accessible sources are gateways, without spending reads on them again.
    seen=set()
    for context in contexts:
        for doc in context['report'].sources:
            for link in (doc.original_links+doc.reference_links)[:4]:
                url=link.get('url','');key=source_identity(url)
                if settings['hops'] and key and key not in seen:
                    seen.add(key)
                    add(task('reference',question,'Inspect an explicit link from a project source; citation does not mean agreement.',4,
                             depth=1,url=url,origin=dict(url=doc.url,title=doc.title,link_label=link.get('title') or link.get('label',''))))
    return dict(version=1,id=uuid.uuid4().hex,created=now(),status='planned',reason='',question=question,
                investigation_revision=state['revision'],profile=deepcopy(state['profile']),settings=settings,tasks=tasks,
                counters=dict(searches=0,reads=0,cache_hits=0,duplicates=0,accepted=0,failed=0,seconds=0),
                captures=[],seen_urls=[],fingerprints=[],host_reads={},search_log=[],citation_edges=[],terminology=[],warnings=[],
                report_id='',cancel_requested=False,lease='',empty_searches=0,outline=outline,basis=research_basis(state))


def refine_plan(state,contexts,settings,parent_id,direction,question,mode,previous=None):
    """Prepare a child in the existing queue; never execute or change the compass."""
    if mode not in {'narrow','redirect','challenge','expand'}:
        raise ValueError('Choose narrow, redirect, challenge, or expand.')
    direction=string(direction,2000,'Parent search direction',True)
    question=string(question,2000,'Refined research question',True)
    parent=next((c['report'] for c in contexts if c['id']==parent_id),None)
    if parent is None:raise ValueError('The parent investigation must belong to this project.')
    if direction not in parent.search_queries:
        raise ValueError('Choose a recorded search direction from the parent investigation.')
    if query_key(question)==query_key(direction):
        raise ValueError('Describe what you want to narrow, redirect, challenge, or expand before preparing a refinement.')
    memory=branch_memory(parent_id,parent)
    memory.steps[-1].topic=report_display(parent)['title']
    inherited=parent.research_memory.lineage
    objective=inherited.get('objective') or state['profile']['question'] or parent.query or parent.topic
    # Current human-edited compass takes precedence; parent snapshot stays in its report.
    profile=deepcopy(state['profile']);profile['question']=question
    pending=[dict(kind='unfinished_direction',text=t['query'],status=t['status'],task_id=t['id'])
             for t in (previous or {}).get('tasks',[]) if t['status'] in {'ready','working','proposed','deferred','failed'}]
    pending += [dict(kind='suggested_follow_up',text=f.question) for f in parent.follow_ups]
    pending += [dict(kind='reported_limit',text=c) for c in parent.cautions if c]
    if not previous:
        pending += [dict(kind='unfinished_direction',**q) for q in inherited.get('open_directions',[])]
    pending += deepcopy(inherited.get('unresolved',[]))
    pending=list({(q['kind'],q['text']):q for q in pending}.values())
    terminology=deepcopy(inherited.get('terminology',[])) + deepcopy((previous or {}).get('terminology',[]))
    terminology=list({(t.get('phrase',''),t.get('url','')):t for t in terminology}.values())
    claims=[dict(claim_id=c['id'],text=c['text'],warnings=c.get('warnings',[]),
                 evidence=deepcopy(c.get('evidence',[])),review=deepcopy(c.get('review')))
            for c in state['claims'] if not c.get('archived')]
    evidence=[dict(report_id=c['id'],url=d.url,title=d.title,status=d.status,
                   scope=d.extraction.get('scope','Captured excerpt')) for c in contexts for d in c['report'].sources]
    memory.root_topic=objective
    memory.lineage=dict(version=1,objective=objective,direction=direction,question=question,mode=mode,
        constraints=profile.get('context',''),aliases=deepcopy(profile.get('aliases',[])),
        source_focus=settings['source_focus'],evidence=evidence,unresolved=pending,
        claims=claims,terminology=terminology,
        parent_title=report_display(parent)['title'])
    # Only this child's question generates new tasks. Other claims stay available
    # as context and review records, not silently scheduled as unrelated searches.
    value=plan(dict(state,profile=profile,claims=[]),[],settings)
    value['basis']=research_basis(state)
    value['research_memory']=memory.model_dump(mode='json')
    value['context_report_ids']=[c['id'] for c in contexts]
    value['context_fingerprints']={c['id']:sha256(c['report'].model_dump_json().encode()).hexdigest() for c in contexts}
    value['tasks'][0].update(kind=mode,reason='Researcher-selected '+mode+' refinement of the recorded parent direction.')
    value['reused_searches']=[]
    prior_ids={s.report_id for s in memory.steps}|{parent_id}
    logs={query_key(t['query']):t for t in (previous or {}).get('tasks',[]) if not t['url'] and 'hits' in t}
    successful={query_key(s['query']) for s in (previous or {}).get('search_log',[]) if s['status']=='returned'}
    for t in value['tasks']:
        old=logs.get(query_key(t['query']))
        if old and query_key(t['query']) in successful:
            t['hits']=deepcopy(old['hits']);t['cursor']=old.get('cursor',0)
            value['reused_searches'].append(dict(query=t['query'],report_id=parent_id,kind='saved_search_results'))
        else:
            found=next((c for c in contexts if c['id'] in prior_ids and
                        query_key(t['query']) in {query_key(q) for q in c['report'].search_queries}),None)
            known_failure=any(query_key(s['query'])==query_key(t['query']) and s['status']!='returned'
                              for s in (previous or {}).get('search_log',[]))
            if found and not known_failure:
                # Legacy reports lack result cursors. Keep a visible deferred task;
                # an explicit decision is needed to repeat a historical query.
                t.update(status='deferred',reason='Already searched in an earlier report. Read its evidence first; approve explicitly to repeat.')
                value['reused_searches'].append(dict(query=t['query'],report_id=found['id'],kind='repeat_deferred'))
    value['reason']='Refinement prepared. Review inherited context and searches, then explicitly start approved research.'
    return value


def validate_refinement(value,state,contexts):
    if not value.get('research_memory',{}).get('lineage'):return
    if value['basis']!=research_basis(state):
        raise ValueError('The research compass or evidence review changed. Prepare this refinement again before starting.')
    present={c['id'] for c in contexts}
    if not set(value.get('context_report_ids',[]))<=present:
        raise ValueError('Inherited research was moved or removed. Prepare this refinement again before starting.')
    for c in contexts:
        expected=value.get('context_fingerprints',{}).get(c['id'])
        if expected and expected!=sha256(c['report'].model_dump_json().encode()).hexdigest():
            raise ValueError('An inherited report changed. Prepare this refinement again to use its current evidence.')


def continue_plan(state,contexts,settings,previous):
    """Explicit new budget for the same project's unfinished ordinary directions."""
    if not previous or previous.get('kind')=='scholarly_acquisition':
        raise ValueError('Choose an ordinary investigation with unfinished directions. Scholarly queues use their existing resume controls.')
    if previous['status'] in {'running','saving'}:raise RuntimeError('Pause research before preparing its continuation.')
    if previous.get('basis'):
        unchanged=previous['basis']==research_basis(state)
    else:
        unchanged=previous['profile']==state['profile'] and previous['investigation_revision']==state['revision']
    if not unchanged:raise ValueError('The question or evidence has changed. Prepare a fresh plan so your corrections guide the research.')
    pending=[t for t in previous['tasks'] if t['status'] in {'ready','working','proposed','deferred'}]
    if not pending:raise ValueError('No unfinished directions remain. Prepare a new question or plan.')
    value=plan(state,contexts,settings)
    if previous.get('research_memory'):
        for key in ('research_memory','context_report_ids','context_fingerprints','reused_searches'):
            value[key]=deepcopy(previous.get(key,[]))
        value['question']=previous['question'];value['profile']=deepcopy(previous['profile'])
        value['outline']=deepcopy(previous.get('outline'))
        parent=next((c['report'] for c in contexts if c['id']==previous.get('report_id')),None)
        if parent:
            memory=branch_memory(previous['report_id'],parent)
            memory.lineage=dict(memory.lineage,mode='continue')
            value['research_memory']=memory.model_dump(mode='json')
    # No completed/rejected query is recreated. Preserve cached hit cursors and
    # approval decisions; carry no private material from another project/store.
    value['tasks']=deepcopy(pending)
    ids={t['id'] for t in value['tasks']}
    for t in value['tasks']:
        if t['status']=='working':t['status']='ready'
        if t['parent'] and t['parent'] not in ids:
            t['previous_parent']=t['parent'];t['parent']=''
        t['previous_new_sources']=t['new_sources'];t['new_sources']=0
        t['previous_attempts']=t['attempts'];t['attempts']=0
        t['log']=[]
    value['continuation']=dict(run_id=previous['id'],report_id=previous.get('report_id',''),
        carried_directions=len(pending),previous_counters=deepcopy(previous['counters']),
        note='New budget for unfinished directions. Earlier results and decisions stay in the previous run; no evidence is promoted.')
    value['reason']='Continuation prepared. Review the remaining directions and new budget before starting.'
    return value


class AdaptiveStore(FolderStore):
    def __init__(self,path):
        super().__init__(path)
        with self.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS adaptive_runs(
                id TEXT PRIMARY KEY,folder_id TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                data TEXT NOT NULL,updated TEXT NOT NULL)''')

    def _run(self,db,owner,folder_id,run_id=None):
        self._folder(db,owner,folder_id)
        row=db.execute('SELECT data FROM adaptive_runs WHERE folder_id=? '+('AND id=? ' if run_id else '')+'ORDER BY updated DESC LIMIT 1',
                       (folder_id,run_id) if run_id else (folder_id,)).fetchone()
        if row is None: return None
        return json.loads(row[0])

    def get_run(self,owner,folder_id,run_id=None):
        with self.connect() as db: return self._run(db,owner,folder_id,run_id)

    def _write(self,db,folder_id,value):
        db.execute('INSERT OR REPLACE INTO adaptive_runs VALUES(?,?,?,?)',(value['id'],folder_id,json.dumps(value,ensure_ascii=False),now()))

    def create_run(self,owner,folder_id,value):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');previous=self._run(db,owner,folder_id)
            if previous and previous['status'] in {'running','saving'}: raise RuntimeError('Pause the active investigation before making another plan.')
            self._write(db,folder_id,value)

    def start(self,owner,folder_id,run_id,recheck=False):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');value=self._run(db,owner,folder_id,run_id)
            if not value: raise FileNotFoundError('Investigation run not found.')
            if recheck and value.get('kind')!='scholarly_acquisition':raise ValueError('Choose a scholarly acquisition run to recheck.')
            allowed={'planned','paused','interrupted','failed','awaiting_review'} | ({'complete'} if recheck else set())
            if value['status'] not in allowed: raise RuntimeError('This run cannot be started. Make a new plan for more research.')
            if recheck:value['recheck_only']=True
            value.update(status='running',reason='',cancel_requested=False,lease=uuid.uuid4().hex,instance=INSTANCE)
            for t in value['tasks']:
                if t['status']=='working': t['status']='ready'
            self._write(db,folder_id,value);return value

    def save(self,owner,folder_id,value):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');current=self._run(db,owner,folder_id,value['id'])
            if not current or current['lease']!=value['lease']: raise RuntimeError('This run has been replaced or resumed elsewhere.')
            value['cancel_requested']=current['cancel_requested']
            self._write(db,folder_id,value)

    def command(self,owner,folder_id,run_id,data):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');value=self._run(db,owner,folder_id,run_id)
            if not value: raise FileNotFoundError('Investigation run not found.')
            if data['action']=='cancel':
                value['cancel_requested']=True
            else:
                if value['status'] in {'running','saving'}: raise RuntimeError('Pause research before editing its directions.')
                t=next((t for t in value['tasks'] if t['id']==data.get('task_id')),None)
                if not t or t['status'] in {'complete','failed'}: raise ValueError('Choose an unfinished direction.')
                decision=data.get('decision')
                if decision not in ('ready','deferred','rejected'): raise ValueError('Choose approve, defer, or reject.')
                if 'query' in data:
                    query=string(data['query'],2000,'Investigative query',True)
                    if t['url']: raise ValueError('Source links cannot be rewritten as queries.')
                    if query_key(query)!=query_key(t['query']):
                        if any(x['id']!=t['id'] and not x['url'] and query_key(x['query'])==query_key(query) for x in value['tasks']):
                            raise ValueError('That investigative query already exists in this plan.')
                        t.pop('hits',None);t.pop('cursor',None)
                    t['query']=query
                t['status']=decision
            self._write(db,folder_id,value);return value

    def recover(self):
        # One engine per data directory. Never auto-resume network operations.
        with self.connect() as db:
            for row in db.execute('SELECT folder_id,data FROM adaptive_runs').fetchall():
                value=json.loads(row['data'])
                if value['status'] in {'running','saving'} and value.get('instance')!=INSTANCE:
                    value.update(status='interrupted',reason='The engine restarted. Resume explicitly; reserved operations still count toward the budget.')
                    self._write(db,row['folder_id'],value)


def public_run(value):
    if not value: return None
    result={k:v for k,v in value.items() if k not in {'captures','excluded_captures','fingerprints','lease','instance','host_reads','semantic_assessment_cache'}}
    result['sources']=[dict(title=d['title'],url=d['url'],status=d['status'],scope=d.get('extraction',{}).get('scope','Captured excerpt')) for d in value['captures']]
    return result


def doc_text(doc):
    return '\n\n'.join(p['text'] for p in doc.text_pages) if doc.text_pages else doc.text


def fingerprint(doc): return sha256(' '.join(doc_text(doc).casefold().split()).encode()).hexdigest()


def discover_terms(doc,question):
    """Only observed phrases, with exact locations; never translation or instructions."""
    import re
    from passage_index import locate_passage
    known=set(words(question));result=[]
    for page in doc.text_pages or [{'text':doc.text}]:
        for m in re.finditer(r'\b([A-Za-z][A-Za-z -]{8,65})\s*\(([A-Z]{2,8})\)',page['text']):
            quote=m.group(); phrase=m.group(1).strip()
            if len(words(phrase))>7 or set(words(phrase))<=known: continue
            locator=locate_passage(doc,quote)
            if locator: result.append(dict(phrase=phrase,alias=m.group(2),quote=quote,url=doc.url,provenance=locator))
            if len(result)==2:return result
    if len(result)<2:
        from serendipity_grounding import extract_leads
        from passage_index import spans
        seeds=[]
        for page in doc.text_pages or [{'text':doc.text}]:
            for start,end in spans(page['text']):
                quote=page['text'][start:end]
                if len(set(words(question)) & set(words(quote)))>=2:
                    seeds.append(dict(excerpt=quote,url=doc.url,title=doc.title,similarity=0))
        for lead in extract_leads(seeds,question,limit=8):
            phrase=lead['phrase'];locator=locate_passage(doc,phrase)
            new=set(words(phrase))-known-set('controls control depends depend measured measurements describes describe results study studies effects effect'.split())
            if len(new)<2:continue
            if locator and not any(x['phrase']==phrase for x in result):
                result.append(dict(phrase=phrase,alias=phrase,quote=phrase,url=doc.url,provenance=locator))
            if len(result)>=2:break
    return result


class Cancelled(Exception): pass
class Exhausted(Exception): pass


def execute(value,contexts,agent,checkpoint,control=lambda:False,clock=time.monotonic):
    """Reserve each operation before I/O; failed/interrupted attempts consume budget."""
    if value.get('kind')=='scholarly_acquisition':
        from scholarly_acquisition import execute_acquisition
        return execute_acquisition(value,contexts,agent,checkpoint,control,clock)
    started=clock();prior_seconds=value['counters']['seconds'];settings=value['settings']
    existing={}
    documents=[d for c in contexts for d in c['report'].sources]+[SourceDoc.model_validate(d) for d in value['captures']]
    for d in documents:
        if d.status in {'ok','thin_text'} and len(doc_text(d).strip())>=90:
            for address in (d.url,d.resolved_url):
                key=source_identity(address)
                if key:existing[key]=d
    knownprints={fingerprint(d) for d in existing.values()}|set(value['fingerprints'])
    seen=set(value['seen_urls']);searches={query_key(x['query']) for x in value['search_log']}
    def save():
        value['counters']['seconds']=round(prior_seconds+clock()-started,3);checkpoint(value)
    def check():
        if control(): raise Cancelled()
        if prior_seconds+clock()-started>=settings['seconds']: raise Exhausted('Execution-time budget reached.')
    def add(t):
        if len(value['tasks'])<TASK_LIMIT and not any(x['id']==t['id'] for x in value['tasks']):value['tasks'].append(t)
    def expand(doc,t):
        if t['depth']<settings['hops']:
            for link in (doc.original_links+doc.reference_links)[:4]:
                url=link.get('url','');key=source_identity(url)
                if not key or key in seen or any(x['url']==url for x in value['tasks']):continue
                add(task('reference',t['query'],'Follow an explicit source reference; agreement is unestablished.',6,t['claim_id'],t['id'],t['depth']+1,url,
                         dict(url=doc.url,title=doc.title,link_label=link.get('title') or link.get('label','')),status='ready' if settings['automatic'] else 'proposed'))
        for term in discover_terms(doc,value['question']):
            if any(x['phrase']==term['phrase'] for x in value['terminology']):continue
            value['terminology'].append(term)
            anchors=' '.join([w for w in words(value['question']) if w not in set(words(term['phrase']))][:4])
            add(task('terminology','"'+term['alias']+'" '+anchors,'Investigate a distinct phrase observed in a retrieved passage; its meaning and relevance still need checking.',5,t['claim_id'],t['id'],t['depth'],origin=term,status='ready' if settings['automatic'] else 'proposed'))
    def read(hit,t):
        check();key=source_identity(hit.url)
        if not key or key in seen:return
        if key in existing:
            seen.add(key);value['seen_urls']=sorted(seen)
            value['counters']['cache_hits']+=1
            t['log'].append(dict(url=hit.url,status='reused_saved_capture',scope=existing[key].extraction.get('scope','Captured excerpt')))
            expand(existing[key],t);save();return
        if value['counters']['reads']>=settings['reads']: raise Exhausted('Source-read budget reached.')
        host=urlsplit(hit.url).hostname or ''
        if value['host_reads'].get(host,0)>=6:
            t['log'].append(dict(url=hit.url,status='host_budget'));save();return
        value['host_reads'][host]=value['host_reads'].get(host,0)+1
        value['counters']['reads']+=1;save()
        try:doc=agent.fetch_text(hit)
        except Exception:doc=None
        # Once a fetch returns, persist its outcome before honoring a pause. A
        # crashed in-flight read remains retryable, with its reserved budget used.
        seen.add(key);value['seen_urls']=sorted(seen)
        if doc is None or doc.status not in {'ok','thin_text'} or len(doc_text(doc).strip())<90:
            value['counters']['failed']+=1;t['log'].append(dict(url=hit.url,status=doc.status if doc else 'fetch_failed'));save();return
        body=doc_text(doc);fp=fingerprint(doc);resolved=source_identity(doc.resolved_url or doc.url)
        if fp in knownprints or resolved in existing:
            value['counters']['duplicates']+=1;t['log'].append(dict(url=hit.url,status='duplicate'));save();return
        # Require both the branch and originating objective to retain context.
        # A named identifier is handled exactly; no claim support is inferred.
        aliases=value['profile'].get('aliases',[])
        root=query_terms(value['question'],aliases);branch=query_terms(t['query'],aliases);actual=set(words(doc.title+' '+body))
        exact=bool(identifiers(t['query']) and identifiers(t['query'])<=identifiers(doc.title+' '+doc.url+' '+body))
        relevant=exact or (len(actual&branch)>=min(2,len(branch)) and bool(root&actual))
        if not relevant:t['log'].append(dict(url=hit.url,status='outside_scope'));save();return
        agent.score_source(doc,value['question'])
        doc.source_assessment=assess_source(doc,value['question'])
        doc.historical_source_type=doc.source_assessment.label
        doc.discovery_queries=[t['query']];doc.discovered_from=(t.get('origin') or {}).get('url','')
        if settings['source_focus']!='all' and doc.historical_source_type!=settings['source_focus']:
            t['log'].append(dict(url=hit.url,status='source_type_unconfirmed',observed_type=doc.historical_source_type));save();return
        knownprints.add(fp);value['fingerprints'].append(fp)
        for address in (hit.url,doc.url,doc.resolved_url):
            identity=source_identity(address)
            if identity:existing[identity]=doc
        seen.add(resolved);value['seen_urls']=sorted(seen)
        value['captures'].append(doc.model_dump(mode='json'));value['counters']['accepted']+=1;t['new_sources']+=1
        t['log'].append(dict(url=hit.url,status='captured',scope=doc.extraction.get('scope','Saved excerpt only.')))
        if t['url'] and t.get('origin'):
            value['citation_edges'].append(dict(source=t['origin']['url'],target=doc.url,depth=t['depth'],relation='linked_reference',support='unassessed'))
        expand(doc,t);save()
    try:
        while True:
            check()
            ready=[t for t in value['tasks'] if t['status']=='ready' and (not t['parent'] or any(p['id']==t['parent'] and p['status']=='complete' for p in value['tasks']))]
            if not ready:
                value.update(status='awaiting_review' if any(t['status']=='proposed' for t in value['tasks']) else 'complete',reason='Review new directions.' if any(t['status']=='proposed' for t in value['tasks']) else 'No approved directions remain. This is not proof of literature completeness.');break
            # Reward productive parents, balance task kinds, and penalize deeper hops.
            def priority(t):
                parent=next((x for x in value['tasks'] if x['id']==t['parent']),{})
                used=sum(x['status']=='complete' and x['kind']==t['kind'] for x in value['tasks'])
                claim_used=sum(x['status']=='complete' and x['claim_id']==t['claim_id'] for x in value['tasks']) if t['claim_id'] else 0
                return t['priority']+min(3,parent.get('new_sources',0))-.5*t['depth']-used-2*claim_used
            affordable=[t for t in ready if t['url'] or 'hits' in t or value['counters']['searches']<settings['searches']]
            if not affordable: raise Exhausted('Search budget reached.')
            if value['counters']['reads']>=settings['reads']: raise Exhausted('Source-read budget reached.')
            t=max(affordable,key=priority);t['scheduled_priority']=priority(t);t['status']='working';t['attempts']+=1;save()
            if t['url']:
                read(SearchResult(url=t['url'],title=(t.get('origin') or {}).get('link_label') or 'Referenced source'),t)
            else:
                if 'hits' not in t:
                    if query_key(t['query']) in searches and any(query_key(x['query'])==query_key(t['query']) and x['task_id']!=t['id'] and x['status']=='returned' for x in value['search_log']):
                        t['log'].append(dict(status='duplicate_query'));t['status']='complete';save();continue
                    if value['counters']['searches']>=settings['searches']:raise Exhausted('Search budget reached.')
                    value['counters']['searches']+=1;searches.add(query_key(t['query']))
                    log=dict(query=t['query'],task_id=t['id'],provider='web/DDGS',status='reserved',at=now());value['search_log'].append(log);save();check()
                    warnings_before=len(agent.search_warnings)
                    events_before=len(getattr(agent,'search_events',[]))
                    try:hits=agent.search(t['query'],max_results=6)
                    except Exception:hits=[];log['status']='provider_failed'
                    if len(agent.search_warnings)>warnings_before:log['status']='partial' if hits else 'provider_failed'
                    log['provider_attempts']=getattr(agent,'search_events',[])[events_before:]
                    for warning in agent.search_warnings[warnings_before:]:
                        if warning not in value['warnings']:value['warnings'].append(warning)
                    if log['status'] not in ('provider_failed','partial'):log['status']='returned'
                    log['candidates']=len(hits)
                    rows=[dict(id=str(i),title=h.title,url=h.url,excerpt=h.snippet) for i,h in enumerate(hits)]
                    t['hits']=[hits[int(row['record']['id'])].model_dump() for row in lexical_rows(rows,t['query'],value['profile'].get('aliases',[]))]
                    t['cursor']=0;save()
                while t['cursor']<len(t['hits']):
                    read(SearchResult.model_validate(t['hits'][t['cursor']]),t)
                    t['cursor']+=1;save()
                value['empty_searches']=value['empty_searches']+1 if t['new_sources']==0 else 0
            t['status']='complete';save()
            if len(value['search_log'])>=3 and all(s['status']=='provider_failed' for s in value['search_log'][-3:]):
                value.update(status='paused',reason='Three search attempts were unavailable. Untried directions are saved; resume later or add a known source. This is a provider failure, not evidence that the literature is empty.');break
            # A dry first topic must not abandon untouched questions/claims.
            untried_roots=any(x['status']=='ready' and not x['parent'] and x['kind'] not in {'terminology','reference'} for x in value['tasks'])
            if value['empty_searches']>=3 and not untried_roots and not any(x['status']=='ready' and x['url'] for x in value['tasks']):
                value.update(status='complete',reason='Three consecutive searches added no new readable, in-scope sources. Remaining directions are retained; no claim of exhaustive coverage.');break
    except Cancelled:value.update(status='paused',reason='Paused between network operations. Captured evidence and reserved budgets are preserved.')
    except Exhausted as exc:value.update(status='complete',reason=str(exc))
    except Exception:
        value.update(status='failed',reason='Research stopped unexpectedly. Captures and the last checkpoint are preserved; resume to continue within the same budget.')
        raise
    finally:save()
    return value


def report_display(report):
    """Extractive library labels for old and new runs; never rewrite the archive."""
    question=report.query or report.topic.removeprefix('Investigation: ')
    queries=[];seen=set()
    for query in report.search_queries:
        key=query_key(query)
        if key and key not in seen:
            seen.add(key);queries.append(query)
    specific=next((q for q in queries if query_key(q)!=query_key(question)),None)
    direction=specific or (queries[0] if queries else '')
    if direction:
        label='Search: '+' '.join(direction.split())
    elif report.sources:
        label='Source reading: '+report.sources[0].title
    else:
        label='Investigation round'
    if len(label)>150:label=label[:147].rsplit(' ',1)[0]+'…'
    if len(queries)>1:label+=f' · {len(queries)} searches'
    return dict(title=label,investigation_question=report.research_memory.lineage.get('objective') or question,
                investigation_refinement={k:v for k,v in report.research_memory.lineage.items() if k in {'mode','question'}},
                investigation_directions=queries[:12],investigation_direction_count=len(queries))


def report_for(value):
    memory=ResearchMemory.model_validate(value.get('research_memory',{}))
    if not memory.lineage:
        memory.lineage=dict(version=1,objective=value['question'],constraints=value['profile'].get('context',''),
                            aliases=value['profile'].get('aliases',[]))
    memory.lineage['open_directions']=[dict(text=t['query'],status=t['status']) for t in value['tasks']
                                    if t['status'] not in {'complete','rejected'}]
    lines=['# Adaptive investigation: '+value['question'],value['reason'],
           'Discovery candidates only. No claim has been automatically supported, contradicted, or verified.']
    lines+=['\n## Searches']+[f'- {s["query"]} ({s["status"]})' for s in value['search_log']]
    lines+=['\n## Source captures']+[f'- {d["title"]}: {d["url"]}' for d in value['captures']]
    if value.get('continuation'):
        lines+=['\n## Research continuity',value['continuation']['note'],
                'Previous run: '+value['continuation']['run_id'],
                'Previous report: '+(value['continuation']['report_id'] or 'No source report saved')]
    lines+=['\n## Research lineage','Project objective: '+memory.lineage['objective'],
            'This investigation: '+value['question'],'Parent report: '+(memory.parent_report_id or 'Root investigation'),
            'Refinement intent: '+memory.lineage.get('mode','original'),
            'Constraints: '+memory.lineage.get('constraints',''),
            'Inherited source references: '+str(len(memory.lineage.get('evidence',[]))),
            'Inherited context is not new independent corroboration. Review records remain with their project claims.',
            '\n### Open directions']+[f'- {t["text"]} ({t["status"]})' for t in memory.lineage['open_directions']]
    lines+=['\n### Inherited questions and limits']+[f'- {x["text"]}' for x in memory.lineage.get('unresolved',[])]
    report=AllusionReport(topic='Investigation: '+value['question'],generated_at=now(),query=value['question'],
        sources=[SourceDoc.model_validate(d) for d in value['captures']],themes=[],niche_signals=[],mainstream_signals=[],
        allusions=[],observations=[],analytical_findings=[],cautions=[value['reason'],'Citation links and retrieval relevance do not establish support.'],
        markdown='\n'.join(lines),search_queries=[s['query'] for s in value['search_log']],source_focus=value['settings']['source_focus'],
        research_memory=memory,search_audit={k:v for k,v in value['counters'].items() if type(v) is int})
    report.topic=report_display(report)['title']
    return report
