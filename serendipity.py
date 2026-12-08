"""Bounded, local-vector discovery of candidate cross-disciplinary analogies.

No generated claims: passages are extracted from abstracts or fetched sources.
Search phrases come from topical source passages, never a preset mechanism menu.
"""
from source_quality import doc_issue, branch_issue
from serendipity_grounding import contextual_query, grounded_leads
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import re
from urllib.parse import urlencode, urlparse

from serendipity_grounding import (source_windows, extract_leads,
                                  assess_pair, shared_context, specific_terms, phrase_in, phrase_overlap, seed_match)
from public_fetch import public_get
from semantic_local import embed, MODEL_NAME
from search_intent import terms
from historical_sources import source_identity as canonical_url
from serendipity_web import WebDiscovery, document_source, document_text
from serendipity_intersections import plan_intersections, joint_evidence
from passage_index import PassageIndex, locate_passage

VERSION = 1
BRANCH_LIMIT = 24
NEGATIVE = re.compile(r'\b(?:no (?:significant|evidence|improvement|benefit|effect)|not (?:statistically )?significant|did not (?:improve|support|reduce|increase|replicate)|failed to|failure of|null (?:result|finding)|unsuccessful|limitations? (?:of|include)|could not (?:replicate|reproduce))\b', re.I)


def abstract_text(work):
    positions = {}
    index = work.get('abstract_inverted_index')
    if not isinstance(index, dict):
        return ''
    for word, indices in index.items():
        if not isinstance(word, str) or not isinstance(indices, list):
            continue
        for position in indices:
            if type(position) is int and 0 <= position < 5000:
                positions[position] = word
    return ' '.join(positions[p] for p in sorted(positions))


def excerpts(text, limit=24):
    """Overlapping windows without changing the underlying source text."""
    result = []
    boundaries=[0]+[m.end() for m in re.finditer(r'(?<=[.!?])\s+',text)]+[len(text)]
    for start in boundaries[:-1]:
        ends=[end for end in boundaries if start+90<=end<=start+1000]
        end=max(ends) if ends else min(len(text),start+1000)
        value = text[start:end].strip()
        if len(value) >= 90:
            result.append(value)
        if len(result) >= limit:
            break
    return result


def negative_passages(doc):
    pages = getattr(doc, 'text_pages', [])
    sections = [(p['page'], p['text'], 'pdf_page', p.get('complete', True)) for p in pages]
    if not sections and doc.status in {'ok', 'thin_text'}:
        sections = [(None, doc.text, 'retrieved_excerpt', False)]
    findings, seen = [], set()
    for page, text, origin, complete in sections:
        for match in NEGATIVE.finditer(text):
            start = max(text.rfind('.', 0, match.start())+1, match.start()-180, 0)
            end = text.find('.', match.end())
            end = min(end+1 if end >= 0 else len(text), match.end()+350)
            quote = text[start:end].strip()
            if quote in seen or len(quote) < 45:
                continue
            seen.add(quote)
            findings.append(dict(title=doc.title, url=doc.url, page=page, excerpt=quote,
                origin=origin, page_complete=complete,
                caveat='Possible negative result or limitation. Inspect the experiment and context; non-significance is not proof of no effect.'))
            if len(findings) == 4:
                return findings
    return findings


def openalex(params):
    response = public_get('https://api.openalex.org/works?' + urlencode(params), timeout=15,
                          max_bytes=3*1024*1024, headers={'User-Agent':'AllusionResearchAgent/0.3'})
    response.raise_for_status()
    data = response.json()
    if not isinstance(data.get('results'), list):
        raise ValueError('Scholarly discovery returned no usable result list.')
    return data


def field_of(work, level='subfield'):
    return ((work.get('primary_topic') or {}).get(level) or {}).get('display_name', '')


def citation_pattern(work, citing, total):
    native = field_of(work, 'field')
    fields = Counter(field_of(w, 'field') for w in citing if field_of(w, 'field'))
    known = sum(fields.values())
    outside = known-fields.get(native, 0) if native else 0
    return dict(native_field=native, inspected=len(citing), classified=known,
        total_available=total, outside=outside, inside=fields.get(native,0),
        fields=dict(fields.most_common()), sampled=total>len(citing),
        notable=bool(native) and known>=10 and outside/known>=.8,
        note='Field labels and citations come from OpenAlex. This is a bounded sample, not proof that a field ignored a paper; field sizes and citation practices differ.')


def title_repeats_topic(title, problem):
    original=set(terms(problem))
    return len(original)>=3 and len(original & set(terms(title)))/len(original)>=.6


def discover(report, problem='', progress=None, encoder=embed, search=openalex, agent=None, web_search=None, research_contexts=None):
    from allusion import AllusionAgent
    owned=agent is None
    agent=agent or AllusionAgent(delay_seconds=0,timeout=10)
    agent.deep_pdf=True
    agent.serendipity_mode=True
    agent.research_topic=problem or report.topic
    try:
        index = PassageIndex(research_contexts, problem.strip()) if research_contexts else None
        connections = index.connections(encoder, progress or (lambda message:None)) if index else []
        evidence_seeds = [item for b in connections for item in b['evidence_pair']]
        result = _discover(report,problem,progress,encoder,search,agent,
                           getattr(agent,'search',None) if web_search is None else web_search,research_contexts,evidence_seeds)
        from hypothesis import attach
        documents=result.pop('_hypothesis_documents',[])
        result=index.attach(result, connections) if index else result
        return attach(result,documents,dict(question=problem))
    finally:
        if owned: agent.session.close()


def _discover(report, problem, progress, encoder, search, agent, web_search,research_contexts=None,evidence_seeds=()):
    from allusion import AllusionAgent, SearchResult
    focus=problem.strip()
    problem = focus or (report.search_intent.focus if report.search_intent else '') or report.topic
    if len(problem) > 2000:
        raise ValueError('Describe the problem in at most 2,000 characters.')
    mode=report.search_intent.mode if report.search_intent else 'subject'
    def stage(message):
        if progress: progress(message)
    result=dict(version=VERSION,grounding_version=2,retrieval_version=5,discovery_version=1,topic=report.topic,problem=problem,
        generated_at=datetime.now(timezone.utc).isoformat(),model=MODEL_NAME,
        mechanisms=[],translations=[],bridges=[],negative_results=[],queries=[],warnings=[],
        origin_fields=[],origin_broad_fields=[],
        audit=dict(candidates=0,with_abstracts=0,full_text_reads=0,topical_sources=0,rejected_pairs=0),
        scope='Source-linked leads, not verified analogies. Shared language and semantic similarity do not establish equivalent problems or transferable solutions.')
    web=WebDiscovery(agent,web_search,result,stage,wide=bool(research_contexts))
    scholarly_unavailable=False
    def scholarly(query):
        nonlocal scholarly_unavailable
        if scholarly_unavailable: return []
        stage('Searching source evidence · '+query[:90])
        result['queries'].append(query)
        try:
            data=search({'search':query,'filter':'has_abstract:true,is_retracted:false','per_page':12})
            return [w for w in data['results'] if not w.get('is_retracted') and re.fullmatch(r'https://openalex.org/W\d+',w.get('id',''))]
        except Exception as exc:
            scholarly_unavailable=True
            if 'HTTP 429' in str(exc):
                result['warnings'].append('OpenAlex is rate-limited. Discovery continued with saved sources and public-web evidence; scholarly coverage is incomplete.')
            else:
                result['warnings'].append('OpenAlex was unavailable. Discovery continued with saved sources and public-web evidence; scholarly coverage is incomplete.')
            return []

    # Establish the subject before attempting to leave it. The old fixed mechanism
    # menu could turn esoteric history into "inverse problems" without any evidence.
    contexts=research_contexts or [{'id':'','report':report}]
    # Novelty is relative to the whole saved folder, including unsampled sources.
    known_folder_urls={canonical_url(url) for c in contexts for d in c['report'].sources for url in (d.url,d.resolved_url) if url}
    questions=[focus or (c['report'].search_intent.focus if c['report'].search_intent else '') or c['report'].topic for c in contexts]
    origin=[];origin_questions={}
    for question in list(dict.fromkeys(questions))[:3 if research_contexts else 1]:
        for work in scholarly(question):
            origin_questions.setdefault(work['id'],question)
            if not any(w['id']==work['id'] for w in origin): origin.append(work)
    sources=[]
    for work in origin:
        sources.append(dict(title=work.get('display_name') or 'Untitled work',url=work['id'],
            text=abstract_text(work),field=field_of(work),broad_field=field_of(work,'field'),
            origin='OpenAlex abstract',work_id=work['id'],question=origin_questions[work['id']],mode=mode))
    report_docs=[];folder_docs={}
    # Interleave reports before bounding the pool, rather than letting the first
    # large report consume it. Keep each passage's own research question.
    for index in range(12 if research_contexts else 24):
        for context,question in zip(contexts,questions):
            current=context['report']
            if index>=len(current.sources): continue
            doc=current.sources[index]
            if doc.status not in {'ok','thin_text'} or doc.intent_match is False or not doc.text or doc_issue(doc,question): continue
            if len(report_docs)>=96: break
            report_docs.append(doc)
            sources.append(dict(title=doc.title,url=doc.url,text=document_text(doc),field='',broad_field='',origin='Saved source text',work_id='',
                question=question,mode='subject' if focus else (current.search_intent.mode if current.search_intent else 'subject'),
                original_question=(current.search_intent.focus if current.search_intent else '') or current.topic,
                discovery_query=(doc.discovery_queries[0] if doc.discovery_queries else ''),
                report_id=context['id'],report_topic=current.topic, supplied_source=doc.supplied_source, source_role=doc.historical_source_type))
            if research_contexts:
                record=folder_docs.setdefault(canonical_url(doc.resolved_url or doc.url),{'doc':doc,'report_ids':[]})
                if context['id'] not in record['report_ids']: record['report_ids'].append(context['id'])
    sources.sort(key=lambda source:source['origin']=='Saved source text',reverse=True)
    def seed_windows():
        windows=[]
        for source in sources:
            for item in evidence_seeds:
                if canonical_url(item['url']) == canonical_url(source['url']):
                    windows.append({k:v for k,v in source.items() if k!='text'} |
                                   {'excerpt':item['excerpt'],'topic_basis':'folder_passage','provenance':item['provenance']})
            eligible=[(p,seed_match(source.get('question',problem),source['title'],p,source.get('mode',mode))) for p in source_windows(source['text'], source.get('question', problem))]
            for passage,basis in [item for item in eligible if item[1]][:3]:
                windows.append({k:v for k,v in source.items() if k!='text'} | {'excerpt':passage,'topic_basis':basis})
        return windows
    windows=seed_windows()
    if len(windows)<3:
        seed_question=questions[0]
        for hit in web.search(seed_question)[:6]:
            doc=web.read(hit)
            if doc: sources.append(document_source(doc)|{'question':seed_question})
        windows=seed_windows()
        if not windows:
            for hit in web.search(seed_question+' research')[:4]:
                doc=web.read(hit)
                if doc: sources.append(document_source(doc)|{'question':seed_question})
            windows=seed_windows()
    windows=windows[:192 if research_contexts else 60]
    if not windows:
        if scholarly_unavailable and not any(s['text'] for s in sources):
            raise RuntimeError('Scholarly discovery is unavailable or rate-limited, and no readable web evidence was retrieved. Try again later; any saved map is preserved.')
        result['warnings'].append('No readable source passage matched this specific question. Check the spelling or describe the process, period, people or constraint in the problem box. No broad substitute topic was used.')
        return result
    stage('Checking the exact question against source passages locally')
    texts=list(dict.fromkeys([w.get('question',problem) for w in windows]+[w['excerpt'] for w in windows]))
    vectors=encoder(texts);lookup={t:vectors[i] for i,t in enumerate(texts)}
    similarities=[float(lookup[w['excerpt']] @ lookup[w.get('question',problem)]) for w in windows]
    ranked=sorted(range(len(windows)),key=lambda i:similarities[i],reverse=True)
    def seed_threshold(window):
        return .50 if window['topic_basis']=='folder_passage' else .62 if window['topic_basis']=='title_and_passage' else .58
    if research_contexts:
        first=[];rest=[];represented=set()
        for i in ranked:
            rid=windows[i].get('report_id','')
            if rid and rid not in represented and similarities[i]>=seed_threshold(windows[i]):
                first.append(i);represented.add(rid)
            else: rest.append(i)
        ranked=first+rest
    seeds=[]; per_source=Counter()
    for i in ranked:
        similarity=similarities[i]
        if similarity<seed_threshold(windows[i]) or per_source[windows[i]['url']] >= (4 if research_contexts else 2): continue
        if any(s['url']==windows[i]['url'] and s['excerpt']==windows[i]['excerpt'] for s in seeds): continue
        seeds.append(windows[i] | {'similarity':round(similarity,3)})
        per_source[windows[i]['url']]+=1
        if len(seeds)==(32 if research_contexts else 10): break
    result['audit']['topical_sources']=len(per_source)
    if research_contexts:
        result['audit']['folder_reports']=len(contexts)
        result['audit']['reports_represented']=len({s['report_id'] for s in seeds if s.get('report_id')})
        result['warnings'].append(f"Folder scope: {len(contexts)} reports; {result['audit']['reports_represented']} supplied selected topical passages. Shared URLs are deduplicated; not every report necessarily yields a connection.")
    result['origin_fields']=list(dict.fromkeys(s['field'] for s in seeds if s['field']))
    result['origin_broad_fields']=list(dict.fromkeys(s['broad_field'] for s in seeds if s['broad_field']))
    leads=grounded_leads(extract_leads(seeds,focus if research_contexts else problem,limit=20),encoder)[:5]
    if not leads:
        result['warnings'].append('The available passages did not support a specific phrase to follow into another field. Add a concrete process or question; no connection was forced.')
        return result
    # Network searches stay bounded, but every represented report can contribute
    # its own phrases to comparisons within the folder. A dominant subject must
    # not consume the five search directions and hide a smaller report's bridge.
    folder_leads=list(leads)
    if research_contexts:
        by_phrase={lead['phrase'].lower():lead for lead in folder_leads}
        for context,question in zip(contexts,questions):
            local_seeds=[s for s in seeds if s.get('report_id')==context['id']]
            for lead in extract_leads(local_seeds,question,limit=2):
                key=lead['phrase'].lower()
                if key in by_phrase:
                    existing=by_phrase[key]
                    for seed in lead['seeds']:
                        if seed not in existing['seeds']: existing['seeds'].append(seed)
                else:
                    lead['id']='folder-'+str(len(folder_leads));folder_leads.append(lead);by_phrase[key]=lead
        folder_leads=grounded_leads(folder_leads,encoder)
        result['audit']['folder_phrase_directions']=len(folder_leads)
    plans=plan_intersections(seeds,lookup,lead_filter=lambda values:grounded_leads(values,encoder)) if research_contexts else []
    result['intersection_searches']=[dict(query=p['query'],questions=[s.get('discovery_query') or s.get('original_question',s['question']) for s in p['seeds']],
        question_basis=['source_discovery_query' if s.get('discovery_query') else 'research_question' for s in p['seeds']],
        phrases=[c['phrase'] for c in p['clues']]) for p in plans]
    result['audit']['intersection_searches']=len(plans)
    result['translations']=[dict(field='From your source evidence',query=l['query'],phrase=l['phrase'],
        mechanism=l['id'],origin='Exact phrase extracted from a topical source',source=l['seeds'][0]) for l in leads]
    candidates={}
    origin_ids={w['id'] for w in origin}
    origin_urls={canonical_url(s['url']) for s in sources}
    origin_urls.update(canonical_url(d.resolved_url) for d in report_docs if d.resolved_url)
    origin_urls.update(canonical_url(w['doi']) for w in origin if w.get('doi'))
    origin_texts={' '.join(s['text'].lower().split()) for s in sources if s['text']}
    def collect(lead,query):
        for work in scholarly(query):
            if work['id'] in origin_ids: continue
            entry=candidates.setdefault(work['id'],dict(work=work,leads=[],queries=[],doc=None))
            if lead not in entry['leads']: entry['leads'].append(lead)
            entry['queries'].append(query)
    for lead in leads:
        collect(lead,lead['query'])

    def add_web(doc,lead,query,via=''):
        key=canonical_url(doc.resolved_url or doc.url)
        if key in origin_urls or ' '.join(document_text(doc).lower().split()) in origin_texts: return
        entry=candidates.setdefault(key,dict(work={},doc=doc,leads=[],queries=[],via=via))
        if lead not in entry['leads']: entry['leads'].append(lead)
        if query not in entry['queries']: entry['queries'].append(query)

    # Search for a third source at the intersection of two different reports.
    # Reserve the first web reads for these combinations, before ordinary phrase searches.
    stage('Combining clues from different research questions')
    compound_batches=[]
    for plan in plans:
        for work in scholarly(plan['query']):
            if work['id'] in origin_ids: continue
            entry=candidates.setdefault(work['id'],dict(work=work,leads=[],queries=[],doc=None))
            entry['leads'].extend(c for c in plan['clues'] if c not in entry['leads'])
            entry['queries'].append(plan['query'])
        compound_batches.append((plan,web.search(plan['query'])))
    for index in range(3):
        for plan,hits in compound_batches:
            if index>=len(hits) or canonical_url(hits[index].url) in known_folder_urls: continue
            doc=web.read(hits[index])
            if doc:
                for clue in plan['clues']: add_web(doc,clue,plan['query'])

    def collect_web(directions,wide=False):
        batches=[]
        for lead in directions:
            query=contextual_query(lead)
            if wide:
                query=query.replace('"'+lead['phrase']+'"',lead['phrase'],1)
                # Carry another phrase from the SAME source into a wider query,
                # avoiding ambiguous names drifting into unrelated search senses.
                siblings=[other for other in leads if other is not lead and
                          any(a['url']==b['url'] for a in lead['seeds'] for b in other['seeds'])]
                if siblings: query+=' '+siblings[0]['phrase']
            batches.append((lead,query,web.search(query)))
        # Round-robin across directions so a single popular phrase cannot use all reads.
        ceiling=(44 if wide else 40) if research_contexts else (28 if wide else 22)
        for index in range(6):
            for lead,query,hits in batches:
                if index>=len(hits): continue
                hit=hits[index]
                if canonical_url(hit.url) in origin_urls: continue
                if web.audit['web_reads']>=ceiling and canonical_url(hit.url) not in web.docs: continue
                doc=web.read(hit)
                if doc: add_web(doc,lead,query)
    collect_web(leads)
    if research_contexts:
        # Additional distinct folder questions get a search turn even when some
        # earlier queries already succeeded. Avoid a single subject owning the crawl.
        expanded=[];covered={s.get('report_id') for l in leads for s in l['seeds']}
        for lead in folder_leads:
            if lead in leads: continue
            if any(s.get('report_id') not in covered for s in lead['seeds']):
                expanded.append(lead);covered.update(s.get('report_id') for s in lead['seeds'])
        expanded+=(l for l in folder_leads if l not in leads and l not in expanded)
        expanded=expanded[:8]
        collect_web(expanded,wide=True)
        for lead in expanded[:3]: collect(lead,lead['query'])
    result['audit']['citation_searches']=0
    if research_contexts and not scholarly_unavailable:
        seed_work_ids={s.get('work_id') for s in seeds}
        for origin_work in [w for w in origin if w['id'] in seed_work_ids][:2]:
            related_leads=[l for l in folder_leads if any(s.get('work_id')==origin_work['id'] for s in l['seeds'])]
            if not related_leads: continue
            for relation in ('cites','cited_by'):
                if scholarly_unavailable: break
                stage('Following scholarly citations and references')
                query=relation+':'+origin_work['id'].rsplit('/',1)[-1]
                result['queries'].append('OpenAlex '+query);result['audit']['citation_searches']+=1
                try:
                    works=search({'filter':query+',has_abstract:true,is_retracted:false','per_page':6})['results']
                except Exception:
                    scholarly_unavailable=True
                    result['warnings'].append('Citation discovery was unavailable; web and completed source searches were retained.')
                    break
                for work in works:
                    if work.get('is_retracted') or not re.fullmatch(r'https://openalex.org/W\d+',work.get('id','')) or work['id'] in origin_ids: continue
                    entry=candidates.setdefault(work['id'],dict(work=work,leads=[],queries=[],doc=None,
                        via=origin_work['id'],citation_route=relation))
                    entry['leads'].extend(l for l in related_leads if l not in entry['leads'])
                    entry['queries'].append('OpenAlex '+query)
    for key,record in folder_docs.items():
        if not key: continue
        candidates[key]=dict(work={},doc=record['doc'],leads=folder_leads,queries=['Existing source in this folder'],
                             internal=True,report_ids=record['report_ids'])

    def candidate_field(entry):
        return entry['doc'].domain if entry['doc'] is not None else field_of(entry['work'])

    def rank_candidates():
        result['audit']['candidates']=len(candidates)
        result['audit']['with_abstracts']=0
        result['audit']['rejected_pairs']=0
        pairs=[]
        for wid,entry in candidates.items():
            work=entry['work'];doc=entry['doc'];field=candidate_field(entry)
            abstract=document_text(doc) if doc is not None else abstract_text(work)
            if not abstract or (doc is not None and doc_issue(doc,problem)): continue
            if doc is None: result['audit']['with_abstracts']+=1
            location=work.get('best_oa_location') or work.get('primary_location') or {}
            url=(doc.resolved_url or doc.url) if doc is not None else (location.get('pdf_url') or location.get('landing_page_url') or work.get('doi') or wid)
            if not entry.get('internal') and (canonical_url(url) in origin_urls or (work.get('doi') and canonical_url(work['doi']) in origin_urls)): continue
            # Preserve physical page boundaries, including gaps in sampled PDFs.
            passages=([p for page in doc.text_pages for p in source_windows(page['text'])]
                      if doc is not None and doc.text_pages else source_windows(abstract))
            candidate_leads=list(entry['leads'])
            if not entry.get('internal'):
                # A source reached through citations or a single clue may still
                # contain both sides of a folder intersection. Check, don't infer.
                for plan in plans:
                    candidate_leads.extend(c for c in plan['clues'] if c not in candidate_leads)
            for lead in candidate_leads:
                eligible=[p for p in passages if phrase_in(lead['phrase'],p) or phrase_overlap(lead['phrase'],p)
                          or any(len(shared_context(lead['phrase'],s['excerpt'],p))>=4 for s in lead['seeds'])]
                for passage in eligible[:4]:
                    for seed in lead['seeds']:
                        if entry.get('internal') and (canonical_url(seed['url'])==canonical_url(url) or
                            not seed.get('report_id') or seed['report_id'] in entry['report_ids']): continue
                        pairs.append(dict(wid=wid,lead=lead,seed=seed,passage=passage,url=url))
        matches={};by_candidate={}
        if not pairs: return []
        stage('Comparing both sides of each possible connection locally')
        texts=list(dict.fromkeys([p['seed'].get('question',problem) for p in pairs]+[p['seed'].get('original_question',p['seed'].get('question',problem)) for p in pairs]+[p['passage'] for p in pairs]+[p['seed']['excerpt'] for p in pairs]))
        embeddings=encoder(texts);lookup={t:embeddings[i] for i,t in enumerate(texts)}
        for pair in pairs:
            direct=float(lookup[pair['passage']] @ lookup[pair['seed'].get('question',problem)])
            agreement=float(lookup[pair['passage']] @ lookup[pair['seed']['excerpt']])
            if branch_issue(dict(source_anchor=pair['seed'],excerpt=pair['passage']),problem):continue
            assessment=assess_pair(pair['lead']['phrase'],pair['seed']['excerpt'],pair['passage'],direct,agreement)
            if not assessment:
                result['audit']['rejected_pairs']+=1
                continue
            work=candidates[pair['wid']]['work']
            if candidates[pair['wid']]['doc'] is not None or not result['origin_fields']: scope='unconfirmed'
            elif field_of(work) in result['origin_fields']: scope='same_field'
            elif field_of(work,'field') in result['origin_broad_fields']: scope='neighboring_field'
            elif field_of(work,'field'): scope='cross_field'
            else: scope='unconfirmed'
            score=.4*direct+.6*agreement
            match=pair | dict(score=score,direct=direct,agreement=agreement,scope=scope,**assessment)
            match['original_query_similarity']=float(lookup[pair['passage']] @ lookup[pair['seed'].get('original_question',pair['seed'].get('question',problem))])
            by_candidate.setdefault(pair['wid'],[]).append(match)
            previous=matches.get(pair['wid'])
            if previous is None or (assessment['tier']=='supported',score)>(previous['tier']=='supported',previous['score']):
                matches[pair['wid']]=match
        for wid,match in matches.items():
            entry=candidates[wid]
            match['new_to_folder']=bool(research_contexts and not entry.get('internal') and canonical_url(match['url']) not in known_folder_urls
                                       and canonical_url(entry['work'].get('doi','')) not in known_folder_urls)
            if match['new_to_folder']:
                joint=joint_evidence(plans,by_candidate[wid])
                if joint: match['intersection']=joint
        # Joint evidence is ranked by its weaker side, not a strong single match.
        return sorted(matches.values(),key=lambda p:(bool(p.get('intersection')),p['tier']=='supported',
            p.get('new_to_folder',False),p['scope'] in {'cross_field','neighboring_field'},p.get('intersection',{}).get('score',p['score'])),reverse=True)

    matches=rank_candidates()
    result['audit']['intersection_wider_searches']=0
    if plans and not any(m.get('intersection') for m in matches):
        stage('Trying broader wording for combined clues')
        batches=[]
        for i,plan in enumerate(plans):
            query=' '.join(c['phrase'] for c in plan['clues'])
            result['audit']['intersection_wider_searches']+=1
            if i<2:
                for work in scholarly(query):
                    if work['id'] in origin_ids: continue
                    entry=candidates.setdefault(work['id'],dict(work=work,leads=[],queries=[],doc=None))
                    entry['leads'].extend(c for c in plan['clues'] if c not in entry['leads']);entry['queries'].append(query)
            batches.append((plan,query,web.search(query)))
        for index in range(3):
            for plan,query,hits in batches:
                if index>=len(hits) or canonical_url(hits[index].url) in known_folder_urls: continue
                if web.audit['web_reads']>=52 and canonical_url(hits[index].url) not in web.docs: continue
                doc=web.read(hits[index])
                if doc:
                    for clue in plan['clues']: add_web(doc,clue,query)
        matches=rank_candidates()
    result['audit']['expanded_searches']=0
    if len(matches)<3:
        # Broaden wording, not subject: use the same source-derived phrases
        # without adjacency quotes. All candidates face the same evidence checks.
        for lead in leads[:3]:
            collect(lead,lead['phrase'])
            result['audit']['expanded_searches']+=1
        collect_web(leads[:3],wide=True)
        matches=rank_candidates()
    # A second hop follows actual source/full-text links, retaining the ORIGINAL
    # question and seed passage checks. Link existence itself is not evidence.
    reference_sources=[]
    for match in matches:
        doc=candidates[match['wid']]['doc']
        if doc is not None: reference_sources.append((doc,match['lead']))
    seed_urls={s['url'] for s in seeds}
    for doc in report_docs:
        if doc.url in seed_urls:
            reference_sources.extend((doc,lead) for lead in leads if any(s['url']==doc.url for s in lead['seeds']))
    reference_limit=12 if research_contexts else 4
    for doc,lead in reference_sources[:12 if research_contexts else 4]:
        for hit in web.follow(doc):
            if web.audit['reference_reads']>=reference_limit: break
            linked=web.read(hit,reference=True)
            if linked: add_web(linked,lead,'Source link from '+doc.url,via=doc.resolved_url or doc.url)
    if web.audit['reference_reads']: matches=rank_candidates()
    selected=[];disciplines=set();selected_urls=set();selected_pairs=set()
    def source_pair(match):
        return frozenset((canonical_url(match['seed']['url']),canonical_url(match['url'])))
    for match in matches:
        field=candidate_field(candidates[match['wid']])
        url=canonical_url(match['url'])
        if field in disciplines or url in selected_urls or source_pair(match) in selected_pairs: continue
        if research_contexts and candidates[match['wid']].get('internal'):
            # Repeated reports on one subject should not fill every branch in
            # a large folder. Prefer a different question and source phrase.
            phrase=specific_terms(match['lead']['phrase'])
            if any(candidates[m['wid']].get('internal') and
                   (m['seed'].get('question')==match['seed'].get('question') or
                    len(phrase & specific_terms(m['lead']['phrase']))/max(1,len(phrase | specific_terms(m['lead']['phrase'])))>=.5)
                   for m in selected): continue
        selected.append(match);disciplines.add(field);selected_urls.add(url);selected_pairs.add(source_pair(match))
        if len(selected)==BRANCH_LIMIT: break
    # Close-field leads are useful too, but never presented as distant discoveries.
    # Fill remaining room with distinct sources, limiting repeated source phrases.
    if len(selected)<BRANCH_LIMIT:
        for match in matches:
            if canonical_url(match['url']) in selected_urls or source_pair(match) in selected_pairs: continue
            if sum(m['lead']['phrase'].casefold()==match['lead']['phrase'].casefold() for m in selected)>=4: continue
            selected.append(match);selected_urls.add(canonical_url(match['url']));selected_pairs.add(source_pair(match))
            if len(selected)==BRANCH_LIMIT: break
    result['branch_limit']=BRANCH_LIMIT
    result['audit']['qualified_candidates']=len(matches)
    result['audit']['supported_leads']=sum(m['tier']=='supported' for m in selected)
    result['audit']['tentative_leads']=sum(m['tier']=='tentative' for m in selected)
    if not selected:
        result['warnings'].append('No candidate passed the question and source-passage checks, including the wider wording search. Fewer or no branches is an intentional result, not a request to substitute a broader topic.')
    if not result['origin_fields']:
        result['warnings'].append('The starting passages have no confirmed origin discipline. Web branches use source hostnames; only scholarly records supply discipline labels. Cross-field distance is unconfirmed.')
    negatives=[]
    try:
        seed_urls={s['url'] for s in seeds}
        for doc in report_docs:
            if doc.url not in seed_urls: continue
            negatives.extend(negative_passages(doc))
        seed_pdfs=[d for d in report_docs if d.url in seed_urls and not d.supplied_source and ('.pdf' in urlparse(d.url).path.lower() or d.extraction.get('format')=='pdf')]
        for seed in seed_pdfs[:2]:
            stage('Inspecting later pages of a source matching your question')
            doc=agent.fetch_text(SearchResult(title=seed.title,url=seed.url,snippet=seed.snippet))
            result['audit']['full_text_reads']+=1
            negatives.extend(negative_passages(doc))
            result.setdefault('pdf_coverage',[]).append(dict(url=seed.url,status=doc.status,**doc.extraction))
        bridge_reads=0
        for match in selected:
            wid=match['wid'];entry=candidates[wid];work=entry['work'];lead=match['lead'];seed=match['seed']
            cached_doc=entry['doc']
            title=cached_doc.title if cached_doc is not None else (work.get('display_name') or work.get('title') or 'Untitled work')
            context=shared_context(lead['phrase'],seed['excerpt'],match['passage'])
            boundary='Shared wording does not establish the same mechanism. Compare the definitions of “'+lead['phrase']+'”, the population or setting, assumptions, scale and outcomes in both passages.'
            bridge=dict(id=sha256(wid.encode()).hexdigest()[:12],title=title,url=match['url'],work_id=wid if work else '',
                field=candidate_field(entry) or 'Unclassified source',native_field=field_of(work,'field'),year=work.get('publication_year'),
                direction=lead['phrase'],mechanism=lead['phrase'],mechanism_id=lead['id'],boundary=boundary,
                similarity=round(match['score'],3),excerpt=match['passage'],
                evidence_origin='Saved source in this folder' if entry.get('internal') else document_source(cached_doc)['origin'] if cached_doc is not None else 'OpenAlex abstract',
                discovery_route='folder_source' if entry.get('internal') else 'citation_trail' if entry.get('citation_route') else 'source_link' if entry.get('via') else 'web_search' if cached_doc is not None else 'scholarly_search',
                target_report_ids=entry.get('report_ids',[]), supplied_source=cached_doc.supplied_source if cached_doc is not None else {}, source_role=cached_doc.historical_source_type if cached_doc is not None else 'unclassified',
                via_url=entry.get('via',''),
                source_anchor=seed,shared_context=context,grounding_version=2,
                evidence_tier=match['tier'],match_type=match['match_type'],match_reason=match['reason'],
                field_scope=match['scope'],query_similarity=round(match['direct'],3),source_similarity=round(match['agreement'],3),
                question='Compare how “'+lead['phrase']+'” is used in '+seed['title']+' and '+title+' in relation to: '+seed.get('question',problem),
                vocabulary=[dict(query=q,mechanism=lead['id'],field=candidate_field(entry)) for q in entry['queries']],citation=None,coverage=None)
            bridge['new_to_folder']=bool(research_contexts and not entry.get('internal') and canonical_url(match['url']) not in known_folder_urls
                                         and canonical_url(work.get('doi','')) not in known_folder_urls)
            if match.get('intersection'):
                bridge['intersection']=match['intersection']
                clues=[e['phrase'] for e in match['intersection']['evidence']]
                bridge['direction']=' ↔ '.join(clues)
                bridge['question']='Investigate how '+ ' and '.join('“'+p+'”' for p in clues)+' relate in '+title+'. Compare the cited passages, look for counterevidence, and distinguish shared terminology from a demonstrated relationship.'
                bridge['boundary']=match['intersection']['note']
            stage('Reading a source with a passage connection · '+title[:65])
            doc=cached_doc
            if doc is None and bridge_reads<5:
                doc=agent.fetch_text(SearchResult(title=title,url=match['url'],snippet=abstract_text(work)))
                bridge_reads+=1;result['audit']['full_text_reads']+=1
            bridge['coverage']=dict(status=doc.status,**doc.extraction) if doc is not None else {'status':'abstract_only'}
            if doc is not None:
                bridge['provenance']=locate_passage(doc,bridge['excerpt'])
            if doc is not None: negatives.extend(negative_passages(doc))
            if work and not scholarly_unavailable and len(result['bridges'])<3:
                stage('Checking the citation sample for this source')
                try:
                    citing=search({'filter':'cites:'+wid.rsplit('/',1)[-1],'per_page':50,'select':'id,primary_topic','sort':'publication_date:desc'})
                    bridge['citation']=citation_pattern(work,citing['results'],citing.get('meta',{}).get('count',len(citing['results'])))
                except Exception:
                    bridge['citation_note']='Citation distribution unavailable; no pattern inferred.'
            result['bridges'].append(bridge)
        seen=set()
        contextual_terms=specific_terms(problem+' '+' '.join(l['phrase'] for l in leads))
        for finding in negatives:
            key=(finding['url'],finding['excerpt'])
            if key in seen or len(specific_terms(finding['excerpt']) & contextual_terms)<2: continue
            seen.add(key);result['negative_results'].append(finding)
            if len(result['negative_results'])==12: break
    finally:
        result['audit']['accepted_web_leads']=sum(b['discovery_route'] in {'web_search','source_link'} for b in result['bridges'])
        result['audit']['folder_connections']=sum(b['discovery_route']=='folder_source' for b in result['bridges'])
        result['audit']['new_sources']=sum(b.get('new_to_folder',False) for b in result['bridges'])
        result['audit']['joint_discoveries']=sum(bool(b.get('intersection')) for b in result['bridges'])
    result['warnings'].append('Each branch shares an extracted phrase or specific terms and contextual evidence with a source matching your question. These checks reduce topic drift; they do not verify claims, establish causation or prove transferability. No fixed disciplinary vocabulary or generated jargon translation was used.')
    from allusion import SourceDoc
    result['_hypothesis_documents']=list(report_docs)
    for entry in candidates.values():
        if entry['doc'] is not None:result['_hypothesis_documents'].append(entry['doc'])
        elif abstract_text(entry['work']):
            work=entry['work'];location=work.get('best_oa_location') or work.get('primary_location') or {}
            url=location.get('pdf_url') or location.get('landing_page_url') or work.get('doi') or work.get('id','')
            result['_hypothesis_documents'].append(SourceDoc(url=url,title=work.get('display_name',''),domain='openalex.org',text=abstract_text(work),status='thin_text',supplied_source={'capture_kind':'registry_abstract'}))
    return result


def markdown(result):
    lines=['## Serendipity map','',result['problem'],'',result['scope'],'',
           'Local model: '+result['model'],'','### Vocabulary to explore','']
    lines += ['- '+t['field']+': '+t['query'] for t in result['translations']]
    for bridge in result['bridges']:
        anchor=bridge.get('source_anchor')
        if anchor:
            lines += ['', 'From your research: '+anchor['title'],anchor['url'],'',
                      'Location: '+anchor.get('provenance',{}).get('locator','Retrieved excerpt; page unavailable'),
                      'Passage role: '+anchor.get('provenance',{}).get('material_kind','unclassified_text'),
                      '> '+anchor['excerpt'].replace('\n','\n> ')]
        lines += ['', '### '+bridge.get('direction',bridge['mechanism'])+' · '+bridge['title'],'',bridge['url'],'',
                  'Source attribution: '+bridge['field'],'','Discovery route: '+bridge.get('discovery_route','scholarly_search')+(('; through '+bridge['via_url']) if bridge.get('via_url') else ''),'',
                  'Starting source phrase: '+bridge['mechanism'],'',
                  'Evidence: '+bridge.get('evidence_tier','source-linked')+'; field scope: '+bridge.get('field_scope','unconfirmed')+'. '+bridge.get('match_reason',''),'',
                  'Evidence ('+bridge['evidence_origin']+'):','', '> '+bridge['excerpt'].replace('\n','\n> '),'',
                  'Location: '+bridge.get('provenance',{}).get('locator','Retrieved excerpt; page unavailable'),
                  'Passage role: '+bridge.get('provenance',{}).get('material_kind','unclassified_text'),
                  'Where the analogy may break: '+bridge['boundary'],'',bridge['question']]
        if bridge.get('citation'):
            c=bridge['citation']
            lines += ['',f"Citations inspected: {c['inspected']} of {c['total_available']}; {c['outside']} outside and {c['inside']} inside the indexed native field, among {c['classified']} classifiable citations.",c['note']]
        if bridge.get('intersection'):
            joint=bridge['intersection'];lines+=['','New to this folder · evidence for two different questions',joint['note']]
            for evidence in joint['evidence']:
                source=evidence['source']
                lines+=['',source.get('original_question',source['question']),source['url'],'> '+source['excerpt'].replace('\n','\n> '),
                        'Matching passage in the new source:', '> '+evidence['excerpt'].replace('\n','\n> ')]
    lines += ['','### Possible negative results and limitations','']
    if not result['negative_results']:
        lines += ['No explicit negative-result passages found in the inspected material. This does not mean the methods succeeded.']
    for finding in result['negative_results']:
        lines += ['',finding['title']+' · '+finding['url']+(f" · PDF page {finding['page']}" if finding['page'] else ''),
                  '', '> '+finding['excerpt'].replace('\n','\n> '),'',finding['caveat']]
    lines += ['','### Search scope','']+['- '+q for q in result['queries']]+['']+['- '+w for w in result['warnings']]
    return '\n'.join(lines)
