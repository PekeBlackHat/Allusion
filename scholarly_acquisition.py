"""Scholarly acquisition inside the existing durable adaptive-run lifecycle.

Metadata locates works; captured passages support comparison; neither establishes
truth or independence. Provider results and source text are untrusted data.
"""
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
import re
import time
from urllib.parse import quote, urlencode, urlsplit, unquote

from allusion import SearchResult, SourceDoc
from historical_sources import source_identity, assess_source
from public_fetch import public_get
from research_retrieval import words
from source_quality import copied_passages, doc_issue
from serendipity_grounding import source_windows, assess_pair, extract_leads, phrase_in, shared_context


def doi(value):
    found=re.search(r'10\.\d{4,9}/[^\s<>"?#]+',unquote(str(value)),re.I)
    identifier=found.group().rstrip('.,;').casefold() if found else ''
    while identifier.endswith(')') and identifier.count(')')>identifier.count('('):identifier=identifier[:-1]
    return identifier


def retry_after(value, stamp):
    try:return max(1,float(value))
    except (ValueError,TypeError):
        try:return max(1,parsedate_to_datetime(value).timestamp()-stamp)
        except (ValueError,TypeError,OverflowError):return 60


def plain(value):
    return re.sub('<[^>]+>',' ',str(value or '')).strip()


def title_match(requested, returned):
    wanted=set(words(requested));actual=set(words(returned));shared=len(wanted & actual)
    # A short institution name inside an unrelated long title is insufficient.
    return shared/max(1,len(wanted))>=.65 and shared/max(1,len(actual))>=.5


def capture_issue(doc):
    body=doc.text.strip()
    # Long flattened lists of index terms are not passage-level evidence.
    # Preserve them for review rather than infer relationships from word overlap.
    if len(body.split())>=100 and body.count('\n')<3 and not re.search(r'[.!?;:\u3002\uff01\uff1f]',body):
        return 'insufficient_passage_structure'
    return ''


def citation_trails(run):
    """Project one report's recorded bibliography. No inferred edges or network access."""
    works = run.get('works', {})
    outgoing, nodes, incoming = {}, {}, set()
    for edge in run.get('citation_edges', []):
        if edge.get('relation') != 'registry_reference':
            continue
        source, target = edge.get('source'), edge.get('target')
        if not all(isinstance(s, str) and s and s == doi(s) for s in (source, target)) or source == target:
            continue
        work = works.get(source, {})
        # The edge log and the saved DOI bibliography must agree. A title
        # lookup, an ordinary hyperlink or a proposed bridge cannot close a chain.
        if (work.get('identity') != 'exact_doi' or work.get('doi') != source
                or work.get('id') != source or target not in work.get('references', [])):
            continue
        outgoing.setdefault(source, {})[target] = True
        incoming.add(target)
        for key in (source, target):
            item = works.get(key, {})
            nodes[key] = dict(title=item.get('title') or key, doi=key)

    # Visit each edge once. Only an ancestor of the current walk can close
    # a loop. Joining an already completed path is ordinary shared provenance.
    trails, visited = [], set()
    starts = sorted(outgoing, key=lambda key: key in incoming)
    for start in starts:
        if start in visited:
            continue
        stack = [(start, iter(outgoing[start]))]
        ancestors = {start}
        visited.add(start)
        while stack:
            node, targets = stack[-1]
            target = next(targets, None)
            if target is None:
                ancestors.remove(node)
                stack.pop()
            elif target in visited or target not in outgoing:
                trails.append(dict(path=[n for n, _ in stack]+[target], loop=target in ancestors))
            else:
                stack.append((target, iter(outgoing[target])))
                visited.add(target)
                ancestors.add(target)
    return dict(nodes=nodes, trails=trails)


def crossref_record(item):
    identifier=doi(item.get('DOI',''))
    return dict(id=identifier,doi=identifier,title=plain((item.get('title') or [''])[0]),
        authors=[' '.join(filter(None,[a.get('given',''),a.get('family','')])) for a in item.get('author',[])],
        publisher=item.get('publisher',''),type=item.get('type',''),provider='Crossref',
        references=list(dict.fromkeys(doi(r.get('DOI','')) for r in item.get('reference',[]) if doi(r.get('DOI',''))))[:50],
        locations=[dict(url=l['URL'],access='unconfirmed',format=l.get('content-type','')) for l in item.get('link',[]) if l.get('URL')][:4]
                  +([dict(url=item.get('URL') or 'https://doi.org/'+identifier,access='landing_page',format='')] if identifier else []),
        abstract=plain(item.get('abstract','')),identity='registry_record',retracted=any('retract' in str(x.get('type','')).lower() for x in item.get('update-to',[])))


def epmc_record(item):
    identifier=doi(item.get('doi',''));pmc=item.get('pmcid','')
    locations=[dict(url=l['url'],access='open_access' if l.get('availabilityCode')=='OA' else 'unconfirmed',format=l.get('documentStyle',''))
               for l in item.get('fullTextUrlList',{}).get('fullTextUrl',[]) if l.get('url') and l.get('documentStyle')!='abs'][:4]
    if re.fullmatch(r'PMC\d+',pmc):locations.insert(0,dict(url='https://pmc.ncbi.nlm.nih.gov/articles/'+pmc+'/',access='repository_full_text',format='html'))
    return dict(id=identifier or item.get('source','')+':'+item.get('id',''),doi=identifier,title=plain(item.get('title','')),
        authors=[a.get('fullName','') for a in item.get('authorList',{}).get('author',[])],publisher=item.get('journalTitle',''),
        type='article',provider='Europe PMC',references=[],locations=locations,abstract=plain(item.get('abstractText','')),
        identity='repository_record',retracted='retracted publication' in str(item.get('pubTypeList',{})).lower())


class Providers:
    """Sequential, bounded requests. Retry-After and cooldown survive restarts."""
    def __init__(self, value, checkpoint, transport=public_get, epoch=time.time):
        self.value=value;self.save=checkpoint;self.transport=transport;self.epoch=epoch

    def request(self, provider, query):
        value=self.value;stamp=self.epoch();key=provider+':'+query
        if key in value['metadata_cache']:
            value['counters']['metadata_cache_hits']+=1
            return dict(status='returned',records=deepcopy(value['metadata_cache'][key]),cached=True)
        state=value['provider_state'].setdefault(provider,dict(not_before=0,failures=0))
        if stamp<state['not_before']:return dict(status='waiting',retry_at=state['not_before'])
        if value['counters']['metadata_requests']>=value['settings']['metadata_requests']:return dict(status='budget')
        wanted=doi(query)
        if provider=='crossref':
            url='https://api.crossref.org/works'+('/'+quote(wanted,safe='') if wanted else '?'+urlencode({'query.bibliographic':query,'rows':4}))
        elif provider=='europepmc':
            url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urlencode(dict(query='DOI:"'+wanted+'"' if wanted else query,format='json',resultType='core',pageSize=4))
        else:raise ValueError('Unknown scholarly provider.')
        value['counters']['metadata_requests']+=1
        log=dict(provider=provider,query=query,url=url,status='reserved',at=stamp)
        value['metadata_log'].append(log);state['not_before']=stamp+1.2;self.save()
        try:
            response=self.transport(url,timeout=15,max_bytes=3*1024*1024,headers={'User-Agent':'Allusion/1.0 scholarly-research','Accept':'application/json'})
            code=response.status_code;log['http_status']=code
            # Honor the advertised interval even when it exceeds our default.
            try:
                interval=float(str(response.headers.get('x-rate-limit-interval','1s')).rstrip('s'))
                limit=float(response.headers.get('x-rate-limit-limit',1))
                state['not_before']=max(state['not_before'],stamp+interval/max(1,limit))
            except (ValueError,TypeError):pass
            if code==429 or code in (500,502,503,504):
                state['failures']+=1
                wait=max(retry_after(response.headers.get('Retry-After'),stamp),min(900,30*2**min(state['failures'],4)))
                state['not_before']=self.epoch()+wait
                log.update(status='rate_limited' if code==429 else 'provider_unavailable',retry_at=state['not_before']);self.save()
                return dict(status=log['status'],retry_at=state['not_before'])
            if code!=200:
                log['status']='not_found' if code==404 else 'access_denied' if code in (401,403) else 'provider_error'
                self.save();return dict(status=log['status'],records=[])
            payload=response.json()
            raw=([payload.get('message',{})] if wanted else payload.get('message',{}).get('items',[])) if provider=='crossref' else payload.get('resultList',{}).get('result',[])
            records=[(crossref_record if provider=='crossref' else epmc_record)(item) for item in raw[:4]]
            records=[r for r in records if r['id'] and r['title'] and not r['retracted']]
            if wanted:
                wrong=[r for r in records if r['doi']!=wanted]
                if wrong:log['identifier_rejections']=[r['id'] for r in wrong]
                records=[r for r in records if r['doi']==wanted]
            log.update(status='returned',records=len(records));state['failures']=0
            value['metadata_cache'][key]=records
            value.setdefault('metadata_cache_times',{})[key]=self.epoch();self.save()
            return dict(status='returned',records=deepcopy(records))
        except Exception as exc:
            state['failures']+=1;state['not_before']=self.epoch()+60
            log.update(status='retrieval_failed',error_type=type(exc).__name__,retry_at=state['not_before']);self.save()
            return dict(status='retrieval_failed',retry_at=state['not_before'])


def diagnose(branch, warnings=()):
    """Separate recorded facts from gaps the previous map did not instrument."""
    anchor=branch.get('source_anchor') or {};gaps=[]
    if copied_passages(anchor.get('excerpt',''),branch.get('excerpt','')):
        gaps.append(dict(category='duplicate_or_dependent_evidence',basis='Captured passages substantially overlap.',certainty='observed'))
    if doi(anchor.get('url','')) and doi(anchor['url'])==doi(branch.get('url','')):
        gaps.append(dict(category='duplicate_or_dependent_evidence',basis='Both URLs identify the same DOI.',certainty='observed'))
    for side in (anchor,branch):
        p=side.get('provenance') or {};coverage=side.get('coverage') or {}
        if p.get('material_kind') in ('catalogue_description','bibliography') or coverage.get('complete') is False:
            gaps.append(dict(category='incomplete_source_acquisition',basis='Catalogue/partial capture on '+str(side.get('title','one side')),certainty='observed'))
    if branch.get('evidence_tier')=='tentative':
        gaps.append(dict(category='weak_conceptual_relationship',basis='Existing map labels this a tentative match; this is not a rejection of the hypothesis.',certainty='unresolved'))
    if any('rate-limit' in w for w in warnings):
        gaps.append(dict(category='provider_rate_limit',basis='Map-level provider limitation; impact on this branch was not recorded.',certainty='scope_unknown'))
    gaps.append(dict(category='insufficient_supporting_evidence',basis='No independent corroboration or human validation recorded for this proposed relationship.',certainty='unresolved'))
    gaps.append(dict(category='verification_behavior_unknown',basis='The baseline lacks rejected-pair traces; access, identifier and verification errors cannot be reconstructed per candidate.',certainty='not_recorded'))
    return dict(branch_id=branch['id'],title=branch.get('direction') or branch.get('mechanism',''),status='unresolved',gaps=gaps,
                priority=10 if branch.get('evidence_tier')=='supported' else 7,checks=[],snapshot=deepcopy(branch))


def acquisition_task(kind, query='', url='', provider='', depth=0, parent='', branch_ids=(), origin=None, priority=8):
    identity='|'.join((kind,provider,doi(query) or query.casefold().strip(),source_identity(url) or ''))
    return dict(id=sha256(identity.encode()).hexdigest()[:20],kind=kind,query=query,url=url,provider=provider,
        depth=depth,parent=parent,branch_ids=list(branch_ids),claim_id='',origin=origin or {},priority=priority,
        status='ready',attempts=0,new_sources=0,log=[],reason='Acquire missing scholarly evidence; the connection remains proposed.')


def add_task(value, item):
    existing=next((t for t in value['tasks'] if t['id']==item['id']),None)
    if existing:
        existing['branch_ids']=list(dict.fromkeys(existing['branch_ids']+item['branch_ids']));return
    if len(value['tasks'])<120:value['tasks'].append(item)


def plan_branches(state, contexts, settings, mapping, branch_ids, previous=None):
    from adaptive_research import plan
    if not mapping or not isinstance(branch_ids,list) or not 1<=len(branch_ids)<=24 or any(not isinstance(b,str) for b in branch_ids):
        raise ValueError('Choose 1–24 saved map branches.')
    selected=[b for b in mapping['bridges'] if b['id'] in branch_ids]
    if len(selected)!=len(set(branch_ids)):raise ValueError('A selected branch is no longer in the saved map.')
    # Reuse adaptive state, budgets, ownership, checkpoints, exports and restart handling.
    profile=deepcopy(state)
    if not profile['profile']['question']:profile['profile']['question']=mapping['problem']
    value=plan(profile,contexts,settings);value['tasks']=[];value['kind']='scholarly_acquisition'
    value.update(branch_reviews=[diagnose(b,mapping.get('warnings',[])) for b in selected],metadata_cache={},metadata_log=[],provider_state={},works={},acquisition_checks=[],
                 baseline_map_hash=sha256(json.dumps(mapping,sort_keys=True).encode()).hexdigest())
    value['settings']['metadata_requests']=settings.get('metadata_requests',16)
    value['counters'].update(metadata_requests=0,metadata_cache_hits=0,independence_unknown=0,dependent_captures=0)
    value['acquisition_policy_version']=4
    if previous and previous.get('kind')=='scholarly_acquisition':
        # A new plan must not bypass provider backoff. Reuse recent metadata only
        # within this already-authorized project; captures live in its reports.
        stamps=dict(previous.get('metadata_cache_times',{}))
        stamps.update({l['provider']+':'+l['query']:l.get('at',0) for l in previous.get('metadata_log',[]) if l['status']=='returned'})
        recent={k for k,stamp in stamps.items() if 0<=time.time()-stamp<86400}
        value['metadata_cache']={k:deepcopy(v) for k,v in previous.get('metadata_cache',{}).items() if k in recent}
        value['metadata_cache_times']={k:stamps[k] for k in value['metadata_cache']}
        value['provider_state']=deepcopy(previous.get('provider_state',{}))
        value['works']=deepcopy(previous.get('works',{}))
        value['reused_run_id']=previous['id']
    for review in sorted(value['branch_reviews'],key=lambda r:-r['priority']):
        b=review['snapshot'];bid=[b['id']]
        for side in (b.get('source_anchor') or {},b):
            query=doi(side.get('url','')) or doi(side.get('title','')) or side.get('title','')[:300]
            if not query:continue
            for provider in ('crossref','europepmc'):
                add_task(value,acquisition_task('metadata',query,provider=provider,branch_ids=bid,priority=review['priority']+2))
            # Preserve original source access as an explicit, bounded task too.
            if side.get('url'):add_task(value,acquisition_task('read',b.get('mechanism','')+' '+value['question'],url=side['url'],branch_ids=bid,priority=6))
        phrase=b.get('mechanism') or b.get('direction','')
        add_task(value,acquisition_task('web','"'+phrase+'" '+ ' '.join(words(value['question'])[:4])+' primary sources original evidence',branch_ids=bid,priority=4))
    return value


def attach_work(doc, task, works):
    """Search provenance is not proof that a retrieved page is the cited work."""
    work=works.get(task.get('origin',{}).get('work_id',''))
    if not work:return
    if doc.supplied_source.get('metadata_provider'):
        for key in ('doi','title','acquisition_identity','metadata_provider'):
            doc.supplied_source.pop(key,None)
    registered=any(source_identity(task['url'])==source_identity(l['url']) for l in work['locations'])
    if registered:
        doc.supplied_source.update(doi=work['doi'],title=work['title'],acquisition_identity='registered_location',metadata_provider=work['provider'])
    else:
        doc.supplied_source['candidate_work']=dict(doi=work['doi'],title=work['title'],identity='unconfirmed_repository_search_hit')


def plan_hypotheses(state,contexts,settings,mapping,branch_ids,previous=None):
    from hypothesis import build
    value=plan_branches(state,contexts,settings,mapping,branch_ids,previous)
    value.update(hypothesis_version=1,tasks=[],proposition_checks=[])
    docs=[d for c in contexts for d in c['report'].sources]
    for review in value['branch_reviews']:
        branch=review['snapshot']
        for side in [branch,branch.get('source_anchor') or {}]:
            work=value['works'].get(doi(side.get('url','')))
            if work:side.setdefault('supplied_source',{}).update(authors=work['authors'],doi=work['doi'])
        h=build(branch,docs,state['profile']);review['hypothesis']=h;review['priority']=h['priority']
        substantive=bool(len(h['origins'])==2 and all('quotation' in gap for gap in h['gaps']))
        if not h['actionable'] and not substantive:
            review.update(status='needs_hypothesis_revision');continue
        for origin in h['origins']:
            url=origin['url'];query=doi(url) or origin['title']
            if query:add_task(value,acquisition_task('metadata',query,provider='crossref',branch_ids=[review['branch_id']],priority=8))
            add_task(value,acquisition_task('read',origin['proposition']['quote'],url=url,branch_ids=[review['branch_id']],priority=10))
        queue_hypothesis_queries(value,review)
    value['reason']='Review the source propositions and evidence gaps before starting. Ambiguous or dependent candidates receive no automatic search budget.'
    return value


def queue_hypothesis_queries(value,review,followup=False):
    for item in review['hypothesis']['queries']:
        task=acquisition_task('web',item['query'],branch_ids=[review['branch_id']],origin=dict(purpose=item['purpose'],hypothesis_id=review['hypothesis']['id']),priority=9)
        task['reason']=item['basis']
        if followup and not value['settings']['automatic']:task['status']='proposed'
        add_task(value,task)


def assess_hypothesis_capture(value,doc,reviews,existing):
    from hypothesis import assess_semantically,build
    output=[]
    for review in reviews:
        # Rebuild quote fidelity against actual captured material, never against
        # an excerpt copied from the map itself.
        prior=review.get('hypothesis')
        updated=build(review['snapshot'],list(existing)+[doc],value['profile'])
        if prior and prior['actionable'] and not updated['actionable'] and all('quotation' in g for g in updated['gaps']):updated=prior
        review['hypothesis']=updated;queue_hypothesis_queries(value,review,followup=True)
        relation=independence(doc,existing,value['works'])
        assessments=[assess_semantically(o['proposition'],doc,value['profile'].get('aliases',[]),independence=relation,cache=value.setdefault('semantic_assessment_cache',{})) for o in updated['origins']]
        output.append(dict(branch_id=review['branch_id'],url=doc.url,assessments=assessments,
                           status='provisional_comparison' if len(assessments)==2 and all(a['status'] in ('provisional_support','provisional_contradiction','dependent_support','mixed_evidence') for a in assessments) else 'insufficient_evidence',
                           verification_status='unverified'))
    value.setdefault('proposition_checks',[]).extend(output)
    return output


def select_task(due,value):
    """Read returned locations before metadata can exhaust the run; share depth."""
    history=value.get('dispatch_history',[])
    pool=due
    if len(history)>=2 and all(k=='metadata' for k in history[-2:]):
        pool=[t for t in due if t['kind']!='metadata'] or due
    depths={t['depth'] for t in pool if t['kind']=='read'}
    if len(depths)>1:
        reads=[t for t in value['tasks'] if t['kind']=='read' and t['attempts']]
        least=min(depths,key=lambda depth:sum(t['depth']==depth for t in reads))
        if history and history[-1]!='metadata':pool=[t for t in pool if t['kind']=='read' and t['depth']==least] or pool
    return max(pool,key=lambda t:t['priority']-.5*t['depth']-.4*sum(p['kind']==t['kind'] and p['status']=='complete' for p in value['tasks']))


def independence(doc, existing, works):
    body=doc.text;current=doi(doc.url) or doi(doc.supplied_source.get('doi',''))
    related=[]
    for prior in existing:
        other=doi(prior.url) or doi(prior.supplied_source.get('doi',''))
        title=words(doc.supplied_source.get('title') or doc.title)
        prior_title=words(prior.supplied_source.get('title') or prior.title)
        if source_identity(doc.resolved_url or doc.url)==source_identity(prior.resolved_url or prior.url):related.append(dict(url=prior.url,reason='saved_source'))
        elif current and current==other:related.append(dict(url=prior.url,reason='same_work'))
        elif copied_passages(body,prior.text):related.append(dict(url=prior.url,reason='copied_text'))
        elif len(title)>=6 and title==prior_title:related.append(dict(url=prior.url,reason='matching_title_requires_identity_review'))
        elif current in works and other in works:
            a,b=works[current],works[other]
            if set(a['authors']) & set(b['authors']):related.append(dict(url=prior.url,reason='shared_authors'))
            elif other in a['references'] or current in b['references']:related.append(dict(url=prior.url,reason='citation_link'))
    return dict(status='dependent_or_related' if related else 'independence_unknown',related=related,
                note='Different URLs, DOIs, publishers, and institutions do not establish independent evidence.')


def validate_capture(doc, reviews, question, encoder):
    """Existing two-sided exact-phrase thresholds, with inspectable failed checks."""
    from passage_index import locate_passage
    issue=capture_issue(doc)
    passages=[p for page in (doc.text_pages or [{'text':doc.text}]) for p in source_windows(page['text'],question)];sides=[]
    clues={}
    for review in reviews:
        branch=review['snapshot'];anchor=branch.get('source_anchor') or {}
        sides.extend([anchor,branch])
        clues[branch['id']]=[]
        for side in (anchor,branch):
            phrase=branch.get('mechanism') or branch.get('direction','')
            if not phrase_in(phrase,side.get('excerpt','')):
                alternatives=extract_leads([dict(excerpt=side.get('excerpt',''),url=side.get('url',''),similarity=1)],question,limit=20)
                phrase=alternatives[0]['phrase'] if alternatives else ''
            clues[branch['id']].append(phrase)
    passages=sorted(dict.fromkeys(passages),key=lambda p:sum(bool(c) and phrase_in(c,p) for pair in clues.values() for c in pair),reverse=True)[:60]
    questions=[s.get('original_question') or s.get('question') or question for s in sides]
    texts=list(dict.fromkeys([question]+questions+passages+[s.get('excerpt','') for s in sides]))
    if not passages:return []
    vectors=encoder(texts);lookup={t:vectors[i] for i,t in enumerate(texts)};results=[]
    for review in reviews:
        b=review['snapshot'];checks=[]
        for side,phrase in zip((b.get('source_anchor') or {},b),clues[b['id']]):
            excerpt=side.get('excerpt','');best=None
            original=side.get('original_question') or side.get('question') or question
            for passage in passages:
                direct=min(float(lookup[passage]@lookup[question]),float(lookup[passage]@lookup[original]));agreement=float(lookup[passage]@lookup[excerpt])
                assessment=assess_pair(phrase,excerpt,passage,direct,agreement)
                passed=not issue and bool(assessment and assessment['tier']=='supported' and assessment['match_type']=='exact_phrase' and direct>=.52)
                context_match=not issue and (bool(assessment) or (direct>=.52 and agreement>=.78 and len(shared_context('',excerpt,passage))>=4))
                candidate=dict(passed=passed,clue=phrase,query_similarity=round(direct,4),source_similarity=round(agreement,4),excerpt=passage,
                               context_match=context_match,
                               provenance=locate_passage(doc,passage),
                               reason=issue or ('Exact-phrase and contextual checks passed.' if passed else 'Exact-phrase, contextual or semantic requirements not satisfied.'))
                if best is None or (passed,context_match,agreement)>(best['passed'],best['context_match'],best['source_similarity']):best=candidate
            checks.append(best)
        results.append(dict(branch_id=b['id'],url=doc.url,clues=clues[b['id']],passages_inspected=len(passages),passage_checks_satisfied=all(c['passed'] for c in checks),sides=checks,
                            relationship_status='proposed',independence='requires_review'))
    return results


def screen_captures(value, encoder, existing=()):
    """Re-evaluate saved captures without a request or modifying original evidence."""
    retained=[];value['acquisition_checks']=[]
    if value.get('hypothesis_version'):value['proposition_checks']=[]
    for review in value['branch_reviews']:review.update(checks=[],status='unresolved')
    all_captures={raw['url']:raw for raw in value['captures']}
    all_captures.update({x['source']['url']:x['source'] for x in value.get('excluded_captures',[])})
    value['excluded_captures']=[]
    for raw in all_captures.values():
        doc=SourceDoc.model_validate(raw)
        origin=next((t for t in value['tasks'] if t.get('url') in (doc.url,doc.resolved_url) and t.get('origin',{}).get('work_id')),None)
        if origin:attach_work(doc,origin,value['works'])
        relation=independence(doc,existing,value['works'])
        doc.supplied_source['acquisition_independence']=relation
        raw=doc.model_dump(mode='json')
        ids={bid for t in value['tasks'] if t.get('url') in (doc.url,doc.resolved_url) for bid in t['branch_ids']}
        reviews=[r for r in value['branch_reviews'] if r['branch_id'] in ids]
        checks=validate_capture(doc,reviews,value['question'],encoder)
        semantic=assess_hypothesis_capture(value,doc,reviews,existing) if value.get('hypothesis_version') else []
        relevant=not capture_issue(doc) and (any(side['context_match'] for check in checks for side in check['sides']) or any(a['status'] in ('provisional_support','provisional_contradiction','dependent_support','mixed_evidence') for c in semantic for a in c['assessments']))
        for check in checks:
            check.update(acquired_in_run=True,retained_for_research=relevant);value['acquisition_checks'].append(check)
            review=next(r for r in reviews if r['branch_id']==check['branch_id']);review['checks'].append(check)
            if check['passage_checks_satisfied']:review['status']='passage_checks_satisfied_needs_review'
        if relevant:retained.append(raw)
        else:
            value.setdefault('excluded_captures',[]).append(dict(source=raw,reason=capture_issue(doc) or 'weak_conceptual_relationship',checks=checks))
    value['captures']=retained;value['counters']['accepted']=len(retained)
    value['screened_out']=[dict(title=x['source']['title'],url=x['source']['url'],reason=x['reason']) for x in value.get('excluded_captures',[])]
    value['acquisition_policy_version']=4


def execute_acquisition(value,contexts,agent,checkpoint,control=lambda:False,clock=time.monotonic,epoch=time.time,transport=public_get,encoder=None):
    from adaptive_research import doc_text
    from semantic_local import embed
    encoder=encoder or embed;started=clock();prior=value['counters']['seconds'];settings=value['settings']
    project_docs=[d for c in contexts if c['id']!=value.get('report_id') for d in c['report'].sources]
    docs=project_docs+[SourceDoc.model_validate(d) for d in value['captures']]
    existing={source_identity(d.resolved_url or d.url):d for d in docs if d.status in ('ok','thin_text')}
    def save():value['counters']['seconds']=round(prior+clock()-started,3);checkpoint(value)
    client=Providers(value,save,transport,epoch)
    def stop():return control() or prior+clock()-started>=settings['seconds']
    def complete(t,status='complete'):t['status']=status;save()
    try:
        if value.pop('recheck_only',False):
            screen_captures(value,encoder,project_docs)
            value.update(status='complete',reason='Saved captures rechecked without network requests; excluded material remains in the acquisition audit.')
            return value
        while True:
            if stop():value.update(status='paused' if control() else 'complete',reason='Paused or active-time budget reached; unfinished evidence tasks are preserved.');break
            ready=[t for t in value['tasks'] if t['status']=='ready' and (not t['parent'] or any(p['id']==t['parent'] and p['status']=='complete' for p in value['tasks']))]
            for t in ready:
                if t['kind']=='metadata':t['not_before']=value['provider_state'].get(t['provider'],{}).get('not_before',0)
            due=[t for t in ready if t.get('not_before',0)<=epoch()]
            due=[t for t in due if (t['kind']!='metadata' or value['counters']['metadata_requests']<settings['metadata_requests'] or t['provider']+':'+t['query'] in value['metadata_cache'])
                 and (t['kind']!='web' or 'hits' in t or value['counters']['searches']<settings['searches'])
                 and (t['kind']!='read' or source_identity(t['url']) in existing or value['counters']['reads']<settings['reads'])]
            if not due:
                waiting=[t for t in ready if t.get('not_before',0)>epoch() and t['kind']=='metadata' and value['counters']['metadata_requests']<settings['metadata_requests']]
                if waiting:value.update(status='paused',reason='Provider cooldown. Resume after the displayed retry time; completed work will not repeat.',retry_at=min(t['not_before'] for t in waiting))
                else:value.update(status='awaiting_review' if any(t['status']=='proposed' for t in value['tasks']) else 'complete',reason='Approved tasks or resource budget exhausted. Unresolved branches remain available.')
                break
            t=select_task(due,value)
            value.setdefault('dispatch_history',[]).append(t['kind'])
            t['status']='working';t['attempts']+=1;save()
            if t['kind']=='metadata':
                outcome=client.request(t['provider'],t['query']);t['log'].append({k:v for k,v in outcome.items() if k!='records'})
                if outcome['status'] in ('waiting','rate_limited','provider_unavailable','retrieval_failed'):
                    t['not_before']=outcome['retry_at'];complete(t,'ready' if t['attempts']<3 else 'failed');continue
                for record in outcome.get('records',[]):
                    # A title search is a candidate lookup, never an exact identifier match.
                    requested=doi(t['query'])
                    if not requested and not title_match(t['query'],record['title']):
                        t['log'].append(dict(status='title_mismatch',title=record['title'],id=record['id']));continue
                    record['identity']='exact_doi' if requested else 'title_candidate'
                    prior_record=value['works'].get(record['id'])
                    if prior_record:
                        for field in ('locations','references'):
                            record[field]=prior_record[field]+[x for x in record[field] if x not in prior_record[field]]
                    value['works'][record['id']]=record
                    for location in record['locations'][:5]:
                        add_task(value,acquisition_task('read',record['title'],url=location['url'],depth=t['depth'],parent=t['id'],branch_ids=t['branch_ids'],origin=dict(work_id=record['id'],location=location,url='https://doi.org/'+record['doi'] if record['doi'] else ''),priority=11 if location['access'] in ('open_access','repository_full_text') or 'pdf' in location.get('format','') else 8))
                    if record['doi'] and t['provider']=='crossref':add_task(value,acquisition_task('metadata',record['doi'],provider='europepmc',depth=t['depth'],parent=t['id'],branch_ids=t['branch_ids'],priority=10))
                    if not any(l['access'] in ('open_access','repository_full_text') for l in record['locations']):
                        # A public repository or author manuscript is a legitimate
                        # alternative, not a bypass of the publisher's access policy.
                        alternative='"'+record['title']+'" '+(' '.join(record['authors'][:1]))+' repository'
                        add_task(value,acquisition_task('web',alternative,depth=t['depth'],parent=t['id'],branch_ids=t['branch_ids'],origin=dict(work_id=record['id']),priority=9))
                    if t['depth']<settings['hops']:
                        for ref in record['references'][:4]:
                            value['citation_edges'].append(dict(source=record['id'],target=ref,depth=t['depth']+1,relation='registry_reference',support='unassessed'))
                            item=acquisition_task('metadata',ref,provider='crossref',depth=t['depth']+1,parent=t['id'],branch_ids=t['branch_ids'],priority=7)
                            if not settings['automatic']:item['status']='proposed'
                            add_task(value,item)
                complete(t);continue
            if t['kind']=='web':
                if 'hits' not in t:
                    value['counters']['searches']+=1;log=dict(query=t['query'],task_id=t['id'],provider='web/DDGS',status='reserved');value['search_log'].append(log);save()
                    try:
                        before=len(agent.search_warnings);hits=agent.search(t['query'],max_results=4)
                        log.update(status='provider_failed' if len(agent.search_warnings)>before else 'returned',candidates=len(hits));t['hits']=[h.model_dump() for h in hits]
                    except Exception:log.update(status='provider_failed');t['hits']=[]
                    save()
                for h in t['hits']:
                    add_task(value,acquisition_task('read',t['query'],url=h['url'],parent=t['id'],branch_ids=t['branch_ids'],origin=dict(link_label=h['title'],**t['origin']),priority=8 if t['origin'].get('work_id') else 5))
                complete(t);continue
            key=source_identity(t['url']);doc=existing.get(key);prechecks=None
            if doc:value['counters']['cache_hits']+=1
            else:
                if key in value['seen_urls']:complete(t);continue
                host=urlsplit(t['url']).hostname or ''
                if value['host_reads'].get(host,0)>=6:t['log'].append(dict(status='host_budget'));complete(t,'deferred');continue
                value['host_reads'][host]=value['host_reads'].get(host,0)+1;value['counters']['reads']+=1;save()
                try:doc=agent.fetch_text(SearchResult(url=t['url'],title=t['origin'].get('link_label') or t['query']))
                except Exception:doc=None
                value['seen_urls'].append(key)
                if doc is None or doc.status not in ('ok','thin_text') or len(doc_text(doc))<90:
                    value['counters']['failed']+=1;t['log'].append(dict(status='inaccessible_source' if doc and doc.status in ('blocked','skipped') else 'retrieval_failure',url=t['url'],observed_status=doc.status if doc else 'fetch_failed'));complete(t,'failed');continue
                body=doc_text(doc);doc.text=body
                issue=doc_issue(doc,value['question'])
                root=set(words(value['question']));branch=set(words(t['query']));actual=set(words(doc.title+' '+body))
                if issue or (not value.get('hypothesis_version') and not (root&actual and len(actual&branch)>=min(2,len(branch)))):
                    t['log'].append(dict(status=issue or 'outside_scope',url=doc.url));complete(t,'failed');continue
                reviews=[r for r in value['branch_reviews'] if r['branch_id'] in t['branch_ids']]
                prechecks=validate_capture(doc,reviews,value['question'],encoder)
                proposition_checks=assess_hypothesis_capture(value,doc,reviews,list(existing.values())) if value.get('hypothesis_version') else []
                proposition_relevant=not capture_issue(doc) and any(a['status'] in ('provisional_support','provisional_contradiction','dependent_support','mixed_evidence') for c in proposition_checks for a in c['assessments'])
                if not proposition_relevant and not any(side['context_match'] for check in prechecks for side in check['sides']):
                    for check in prechecks:
                        check.update(acquired_in_run=True,retained_for_research=False);value['acquisition_checks'].append(check)
                        next(r for r in reviews if r['branch_id']==check['branch_id'])['checks'].append(check)
                    value.setdefault('excluded_captures',[]).append(dict(source=doc.model_dump(mode='json'),reason=capture_issue(doc) or 'weak_conceptual_relationship',checks=prechecks))
                    value.setdefault('screened_out',[]).append(dict(title=doc.title,url=doc.url,reason=capture_issue(doc) or 'weak_conceptual_relationship'))
                    t['log'].append(dict(status='weak_conceptual_relationship',url=doc.url));complete(t,'failed');continue
                attach_work(doc,t,value['works'])
                relation=independence(doc,list(existing.values()),value['works'])
                t['independence']=relation
                doc.supplied_source['acquisition_independence']=relation
                value['counters']['dependent_captures' if relation['related'] else 'independence_unknown']+=1
                doc.discovery_queries=[t['query']];doc.discovered_from=t['origin'].get('url','')
                doc.source_assessment=assess_source(doc,value['question']);doc.historical_source_type=doc.source_assessment.label
                if settings['source_focus']!='all' and doc.historical_source_type!=settings['source_focus']:
                    t['log'].append(dict(status='source_type_unconfirmed',observed_type=doc.historical_source_type));complete(t,'failed');continue
                if any(x['reason'] in ('same_work','copied_text','saved_source') for x in relation['related']):
                    # Retain fuller captures of an existing work, but never count
                    # a new mirror or edition as independent corroboration.
                    peers=[d for d in existing.values() if d.url in {x['url'] for x in relation['related']}]
                    if peers and len(body)<=max(len(doc_text(d)) for d in peers):
                        value['counters']['duplicates']+=1;t['log'].append(dict(status='duplicate_or_dependent_evidence',url=doc.url));complete(t);continue
                value['captures'].append(doc.model_dump(mode='json'));value['counters']['accepted']+=1;t['new_sources']+=1
                existing[key]=doc;existing[source_identity(doc.resolved_url or doc.url)]=doc
                t['log'].append(dict(status='captured',url=doc.url,scope=doc.extraction.get('scope','Unknown coverage')));save()
            reviews=[r for r in value['branch_reviews'] if r['branch_id'] in t['branch_ids']]
            if value.get('hypothesis_version') and prechecks is None:assess_hypothesis_capture(value,doc,reviews,list(existing.values()))
            if not t.get('validated'):
                checks=prechecks if prechecks is not None else validate_capture(doc,reviews,value['question'],encoder)
                for check in checks:
                    check['acquired_in_run']=any(d['url']==doc.url for d in value['captures'])
                    value['acquisition_checks'].append(check)
                    review=next(r for r in reviews if r['branch_id']==check['branch_id']);review['checks'].append(check)
                    review['status']='passage_checks_satisfied_needs_review' if any(c['passage_checks_satisfied'] and c['acquired_in_run'] for c in review['checks']) else 'unresolved'
                t['validated']=True;save()
            if t['depth']<settings['hops']:
                for link in (doc.original_links+doc.reference_links)[:4]:
                    if not link.get('url'):continue
                    item=acquisition_task('read',t['query'],url=link['url'],depth=t['depth']+1,parent=t['id'],branch_ids=t['branch_ids'],origin=dict(url=doc.url,link_label=link.get('title','')),priority=6)
                    if not settings['automatic']:item['status']='proposed'
                    add_task(value,item)
            complete(t)
    except Exception:
        value.update(status='failed',reason='Acquisition interrupted; saved tasks, provider cooldowns and evidence remain resumable.');raise
    finally:save()
    return value

