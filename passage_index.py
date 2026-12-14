"""Local, extractive folder evidence retrieval with exact passage provenance.

All captured text is indexed lexically. A disclosed, balanced subset is compared
with local embeddings; nothing here invents a quotation or a historical claim.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import math
import re

import numpy as np

from source_quality import passage_issue, doc_issue, copied_passages, curate, phrase_quality, GENERIC_LABEL
from historical_sources import source_identity
from serendipity_grounding import specific_terms, extract_leads, topic_match, PHRASE_STOP

INDEX_VERSION = 1
SEMANTIC_LIMIT = 2048
PAIR_LIMIT = 6000
FURNITURE = re.compile(r'\b(?:all rights reserved|copyright notice|permission is hereby|subscription rates|submission guidelines|editorial board|terms of use|privacy policy|cookie policy)\b', re.I)
EDITORIAL = re.compile(r'\b(?:introduction to (?:the )?digital edition|editor[’\']?s (?:note|preface)|editorial (?:note|preface)|about (?:this|the) (?:digital )?edition)\b', re.I)
ORIGINAL = re.compile(r'\b(?:original text|transcription|transcript|translation of (?:the )?(?:letter|document|manuscript))\b', re.I)
ANALYSIS = re.compile(r'\b(?:this (?:paper|article|chapter) (?:argues|examines|discusses)|I (?:argue|critique|interpret)|close reading|literary study|historical analysis)\b', re.I)
REFERENCE = re.compile(r'^(?:references|bibliography|works cited)\s*$', re.I)
ENTITY = re.compile(r'\b(?:[A-Z][a-zÀ-ž]{2,}(?:[ -][A-Z][a-zÀ-ž]{2,}){0,3}|[A-Z]{3,8})\b')
ENTITY_STOP = set('the this that these those among according although however moreover introduction conclusion figure table plate chapter section journal university press volume london new york england author copyright manuscript bestiary medieval research article paper first second book'.split())
CONTEXT_NOISE = specific_terms(' '.join(PHRASE_STOP)) | set('another there here same them then perhap known date mention say form book journal volume press university'.split())


def bibliographic_excerpt(value):
    citation = re.search(r'\b(?:university press|ISBN|\d+\s+pp\.|table of contents|introduction, text and commentary)\b',value,re.I)
    narrative = re.search(r'\b(?:is|are|was|were|has|have|had|argues?|examines?|describes?|discusses?|depends?|governs?|regulates?|maintains?|used|uses|appears?|proposes?|suggests?|found|shows?|demonstrates?)\b',value,re.I)
    return bool(citation and not narrative)


def normalized(value):
    return ' '.join(value.replace('\u00ad', '').casefold().split())


def entities(value):
    found = {}
    for match in ENTITY.finditer(value):
        name = match.group()
        # Retain names within sentences as well as at their beginning, but never
        # manufacture a multiword name by joining catalogue lines.
        words = name.split()
        while words and words[0].lower() in ENTITY_STOP:
            words.pop(0)
        name = ' '.join(words)
        if name and all(w.lower() not in ENTITY_STOP for w in words):
            key = tuple(sorted(specific_terms(name)))
            if key:
                found[key] = name
    for match in re.finditer(r'\b10\.\d{4,9}/[^\s<>]+|\b[A-Z]{2,6}[- ]?\d{3,}(?:\.\d+)?\b', value):
        name = match.group().rstrip('.,;)')
        found[(name.lower(),)] = name
    return found


def spans(text):
    """Exact, overlapping sentence windows; never truncate a long source early."""
    boundaries = [0] + [m.end() for m in re.finditer(r'(?<=[.!?])\s+|\n\s*\n', text)]
    breaks = []
    for offset in range(850, len(text), 850):
        nearby = re.search(r'\s+', text[offset:offset+150])
        if nearby: breaks.append(offset+nearby.end())
    boundaries = sorted(set(boundaries + breaks + [len(text)]))
    start = 0
    while start < len(text):
        choices = [b for b in boundaries if start + 220 <= b <= start + 1000]
        end = max(choices) if choices else min(len(text), start + 1000)
        while start < end and text[start].isspace():
            start += 1
        stop = end
        while stop > start and text[stop - 1].isspace():
            stop -= 1
        if stop - start >= 90:
            yield start, stop
        if end >= len(text):
            break
        overlap = [b for b in boundaries if start + 300 <= b < end]
        start = max(overlap) if overlap else end


def section_heading(text):
    for line in text.splitlines()[:8]:
        line = line.strip()
        if EDITORIAL.search(line) or REFERENCE.fullmatch(line) or ORIGINAL.fullmatch(line):
            return line[:160]
        if (8 <= len(line) <= 100 and len(line.split()) >= 3 and line.isupper()
            and not re.search(r'\d|\b(?:ISBN|ISSN|PLATE|FIGURE)\b', line)):
            return line
    return ''


def material(doc, passage, section):
    assessment = getattr(doc, 'source_assessment', None)
    kind = getattr(assessment, 'material_kind', '')
    if EDITORIAL.search(section):
        return 'editorial_commentary', 'An editorial heading identifies this section; verify its boundaries.'
    if REFERENCE.fullmatch(section):
        return 'bibliography', 'A references heading identifies this section.'
    if kind in {'catalogue', 'guide', 'metadata_only', 'possible_original'} and len(doc.text) < 1600:
        return 'catalogue_description', 'This short record describes an item; it is not a transcription or image reading.'
    if ORIGINAL.search(section):
        return 'original_text', 'A transcription or original-text heading is present; attribution and edition still need checking.'
    if ANALYSIS.search(passage) or doc.historical_source_type == 'secondary':
        return 'scholarly_commentary', 'Interpretive language or the document assessment indicates commentary; quotations may be embedded.'
    if doc.historical_source_type == 'primary' and kind in {'historical_document', 'reproduction', 'artifact'}:
        return 'original_text', 'Based on the document assessment, not independent verification of this passage.'
    return 'unclassified_text', 'The passage role is uncertain; no role was inferred from your citation alone.'


def locate_passage(doc, excerpt):
    """Return a locator only when the quoted characters really occur there."""
    section = ''
    for page in doc.text_pages or [{'page':None, 'text':doc.text, 'complete':False}]:
        section = section_heading(page['text']) or (section if EDITORIAL.search(section) else '')
        start = page['text'].find(excerpt)
        if start >= 0:
            role, basis = material(doc, excerpt, section)
            return dict(page=page['page'], section=section, start=start, end=start+len(excerpt),
                        offset_scope='pdf_page' if page['page'] else 'saved_text',
                        locator=f'PDF page {page["page"]}' if page['page'] else f'Saved text, characters {start+1}–{start+len(excerpt)}',
                        material_kind=role, material_basis=basis, page_complete=bool(page.get('complete')),
                        citation=doc.supplied_source.get('citation', ''))
    return None


class PassageIndex:
    def __init__(self, contexts, focus=''):
        self.records = []
        self.docs = {}
        self.focus = focus
        self.audit = dict(version=INDEX_VERSION, sources=0, passages=0, semantic_passages=0,
                          semantic_limit=SEMANTIC_LIMIT, candidate_pairs=0, compared_pairs=0,
                          skipped_duplicate_sources=0, incomplete_sources=0)
        self.coverage = []
        fingerprints = set()
        # Prefer the fullest saved capture when the same URL appears in several
        # reports, while retaining each report's question for relevance checks.
        ordered = [dict(id=c['id'],report=c['report'].model_copy(update={'sources':[d]}))
                   for c in contexts for d in c['report'].sources]
        ordered.sort(key=lambda c:sum(len(p['text']) for p in c['report'].sources[0].text_pages)
                     or len(c['report'].sources[0].text),reverse=True)
        for context in ordered:
            report = context['report']
            question = focus or (report.search_intent.focus if report.search_intent else '') or report.topic
            for doc in report.sources:
                if doc.status not in {'ok', 'thin_text'} or not doc.text or doc.intent_match is False:
                    continue
                key = source_identity(doc.resolved_url or doc.url)
                if not key:
                    continue
                query = dict(question=question,mode='subject' if focus else (report.search_intent.mode if report.search_intent else 'subject'),
                             report_id=context['id'],report_topic=report.topic,
                             original_question=(report.search_intent.focus if report.search_intent else '') or report.topic)
                if key in self.docs:
                    self.docs[key]['reports'].append(context['id'])
                    self.docs[key]['questions'].append(query)
                    continue
                pages = doc.text_pages or [{'page':None, 'text':doc.text, 'complete':False}]
                fingerprint = sha256(normalized('\n'.join(p['text'] for p in pages)).encode()).hexdigest()
                if fingerprint in fingerprints:
                    self.audit['skipped_duplicate_sources'] += 1
                    continue
                fingerprints.add(fingerprint)
                self.docs[key] = dict(doc=doc, reports=[context['id']], question=question, questions=[query])
                complete = bool(doc.extraction.get('complete'))
                self.audit['incomplete_sources'] += not complete
                self.coverage.append(dict(title=doc.title, url=doc.url, pages_indexed=[p['page'] for p in pages if p['page']],
                                          captured_complete=complete, scope=doc.extraction.get('scope', 'Saved excerpt only.')))
                section = ''
                for page in pages:
                    body = page['text']
                    heading = section_heading(body)
                    section = heading or (section if EDITORIAL.search(section) else '')
                    # A new article title can follow volume front matter. No
                    # section boundaries are inferred from the PDF's page count.
                    for start, end in spans(body):
                        excerpt = body[start:end]
                        role, basis = material(doc, excerpt, section)
                        record = dict(id=sha256(f'{key}|{page["page"]}|{start}|{end}|{excerpt}'.encode()).hexdigest()[:20],
                                      key=key, title=doc.title, url=doc.url, excerpt=excerpt,
                                      report_id=context['id'], report_topic=report.topic, question=question,
                                      mode='subject' if focus else (report.search_intent.mode if report.search_intent else 'subject'),
                                      original_question=(report.search_intent.focus if report.search_intent else '') or report.topic,
                                      supplied_source=doc.supplied_source, source_role=doc.historical_source_type,
                                      provenance=dict(page=page['page'], section=section, start=start, end=end,
                                          offset_scope='pdf_page' if page['page'] else 'saved_text',
                                          locator=f'PDF page {page["page"]}' if page['page'] else f'Saved text, characters {start + 1}–{end}',
                                          material_kind=role, material_basis=basis,
                                          page_complete=bool(page.get('complete')), citation=doc.supplied_source.get('citation', '')))
                        record['_terms'] = specific_terms(excerpt)
                        record['_entities'] = entities(excerpt)
                        self.records.append(record)
        for record in self.records:
            record['_questions'] = self.docs[record['key']]['questions']
        self.audit.update(sources=len(self.docs), passages=len(self.records))

    @staticmethod
    def public(record):
        return {k:v for k,v in record.items() if not k.startswith('_') and k != 'key'}

    def locate(self, url, excerpt):
        key = source_identity(url)
        entry = self.docs.get(key)
        if not entry:
            entry = next((v for v in self.docs.values() if source_identity(v['doc'].url) == key), None)
        if not entry:
            return None
        return locate_passage(entry['doc'], excerpt)

    def eligible(self, record):
        role = record['provenance']['material_kind']
        if passage_issue(record['excerpt'],self.focus or record['question']) or doc_issue(self.docs[record['key']]['doc'],self.focus or record['question']):return False
        if role == 'bibliography' or FURNITURE.search(record['excerpt']) or bibliographic_excerpt(record['excerpt']):
            return False
        if role == 'editorial_commentary' and not any(EDITORIAL.search(q['question']) for q in record['_questions']):
            return False
        if not any(q['mode'] != 'words' or topic_match(q['question'],record['excerpt'],'words') for q in record['_questions']):
            return False
        return True

    def connections(self, encoder, progress=lambda message:None, limit=24):
        eligible = [i for i,r in enumerate(self.records) if self.eligible(r)]
        if len({self.records[i]['key'] for i in eligible}) < 2:
            return []
        progress('Indexing names, references, and concepts throughout the captured sources')
        postings = defaultdict(list)
        doc_terms = defaultdict(set)
        for i in eligible:
            r = self.records[i]
            for term in r['_terms']:
                postings[term].append(i)
                doc_terms[term].add(r['key'])
        weights = {t:math.log(1 + len(self.docs)/len(keys)) for t,keys in doc_terms.items()}
        candidates = {}
        for i in eligible:
            left = self.records[i]
            counts = Counter()
            for term in sorted(left['_terms'], key=lambda t:weights[t], reverse=True)[:24]:
                for j in postings[term]:
                    if j > i and self.records[j]['key'] != left['key']:
                        counts[j] += weights[term]
            per_doc = Counter()
            for j, score in counts.most_common():
                right = self.records[j]
                shared = left['_terms'] & right['_terms']
                if len(shared) < 3 or per_doc[right['key']] >= 2:
                    continue
                common_names = left['_entities'].keys() & right['_entities'].keys()
                candidates[(i,j)] = score + 3*len(common_names)
                per_doc[right['key']] += 1
        candidates = dict(sorted(candidates.items(), key=lambda p:p[1], reverse=True)[:PAIR_LIMIT])
        self.audit['candidate_pairs'] = len(candidates)
        # Balanced selection: long documents and early reports cannot consume
        # every embedding. Lexical candidates nominate late pages first.
        priorities = Counter()
        for (i,j),score in candidates.items():
            priorities[i] = max(priorities[i], score)
            priorities[j] = max(priorities[j], score)
        by_doc = defaultdict(list)
        for i in eligible:
            by_doc[self.records[i]['key']].append(i)
        queues = []
        for indices in by_doc.values():
            ranked = sorted(indices, key=lambda i:priorities[i], reverse=True)
            spread = indices[::max(1,len(indices)//16)]
            queue = []
            for offset in range(max(len(ranked),len(spread))):
                for seq in (ranked,spread):
                    if offset < len(seq) and seq[offset] not in queue:
                        queue.append(seq[offset])
            queues.append(queue)
        selected = []
        for offset in range(max(map(len, queues))):
            for queue in queues:
                if offset < len(queue): selected.append(queue[offset])
                if len(selected) == SEMANTIC_LIMIT: break
            if len(selected) == SEMANTIC_LIMIT: break
        self.audit['semantic_passages'] = len(selected)
        progress(f'Comparing {len(selected)} passages across {len(by_doc)} sources on this computer')
        texts = list(dict.fromkeys([self.records[i]['excerpt'] for i in selected] +
                                  [q['question'] for i in selected for q in self.records[i]['_questions']]))
        vectors = encoder(texts)
        lookup = {t:vectors[n] for n,t in enumerate(texts)}
        matrix = np.array([lookup[self.records[i]['excerpt']] for i in selected])
        positions = {i:n for n,i in enumerate(selected)}
        # Semantic neighbors can contribute even without an exact shared phrase.
        for offset in range(0,len(selected),128):
            similarities = matrix[offset:offset+128] @ matrix.T
            for n,row in enumerate(similarities):
                i = selected[offset+n]
                count = 0
                for pos in np.argsort(-row):
                    j = selected[int(pos)]
                    if row[pos] < .68: break
                    if i == j or self.records[i]['key'] == self.records[j]['key']: continue
                    pair = tuple(sorted((i,j)))
                    candidates.setdefault(pair,0)
                    count += 1
                    if count == 3: break
        matches = []
        for i,j in candidates:
            if i not in positions or j not in positions: continue
            left,right = self.records[i], self.records[j]
            self.audit['compared_pairs'] += 1
            a,b = left['excerpt'], right['excerpt']
            if normalized(a) == normalized(b) or copied_passages(a,b): continue
            common = left['_terms'] & right['_terms']
            question_terms = specific_terms(left['question']+' '+right['question'])
            names = sorted(left['_entities'].keys() & right['_entities'].keys(),
                           key=lambda key:(-len(set(key) & question_terms),key))
            shared_names = [left['_entities'][key] for key in names]
            agreement = float(lookup[a] @ lookup[b])
            if len(common) < 3 or agreement < (.64 if names else .74): continue
            # Both sides need context beyond a repeated person, acronym, or DOI.
            name_terms = set().union(*(set(key) for key in names)) if names else set()
            context = common - name_terms
            if len(context) < 2: continue
            chosen_queries = []
            for r in (left,right):
                valid = [q for q in r['_questions'] if r['_terms'] & specific_terms(q['question'])
                         and (q['mode']!='words' or topic_match(q['question'],r['excerpt'],'words'))]
                chosen_queries.append(max(valid,key=lambda q:float(lookup[r['excerpt']] @ lookup[q['question']])) if valid else None)
            if any(q is None for q in chosen_queries): continue
            relevance = [float(lookup[r['excerpt']] @ lookup[q['question']]) for r,q in zip((left,right),chosen_queries)]
            if min(relevance) < .43: continue
            lead = ''
            for item in extract_leads([dict(excerpt=a,url=left['url'],similarity=agreement)], '', limit=12):
                if normalized(item['phrase']) in normalized(b) and '\n' not in item['phrase']:
                    lead = item['phrase'];break
            if not names and not lead and (len(context) < 5 or agreement < .80): continue
            useful_names=[n for n in shared_names if set(n.lower().split())-GENERIC_LABEL and (len(n.split())>1 or specific_terms(n)&question_terms)]
            direction = ' · '.join(useful_names[:2]) or (lead if phrase_quality(lead) else '')
            if not direction:
                direction = ' · '.join(sorted(context, key=lambda t:weights.get(t,0), reverse=True)[:3])
            if len(direction) > 90: direction = direction[:87] + '…'
            tier = 'supported' if (names or lead) and agreement >= .72 and len(context) >= 3 else 'tentative'
            if any(r['provenance']['material_kind'] in {'catalogue_description','unclassified_text'} for r in (left,right)):
                tier = 'tentative'
            matches.append((agreement + min(len(names),3)*.05, left, right, direction, tier,
                            shared_names, sorted(context), relevance, agreement, chosen_queries))
        chosen = []
        pairs = defaultdict(list)
        for _,left,right,direction,tier,names,context,relevance,agreement,chosen_queries in sorted(matches,key=lambda m:m[0],reverse=True):
            pair = tuple(sorted((left['key'],right['key'])))
            signal = set(names) or specific_terms(direction)
            if len(pairs[pair]) >= 2 or any(signal & prior for prior in pairs[pair]): continue
            pairs[pair].append(signal)
            anchor = self.public(left)
            target = self.public(right)
            anchor.update(chosen_queries[0]);target.update(chosen_queries[1])
            assertion = ('Shared references: '+', '.join(names[:2])+'. ' if names else 'The passages share specific terminology. ')
            assertion += 'Compare the quoted context; a shared reference does not establish influence, agreement, or causation.'
            doc = self.docs[right['key']]['doc']
            chosen.append(dict(id=sha256((left['id']+right['id']).encode()).hexdigest()[:12],
                title=right['title'],url=right['url'],work_id='',field=doc.domain,native_field='',year=None,
                direction=direction,mechanism=direction,mechanism_id='passage-index',
                excerpt=right['excerpt'],source_anchor=anchor,provenance=right['provenance'],
                evidence_pair=[anchor,target],connection_claim=assertion,
                shared_references=names,shared_context=context,similarity=round(agreement,3),
                query_similarity=round(min(relevance),3),source_similarity=round(agreement,3),
                evidence_tier=tier,match_type='shared_reference' if names else 'passage_context',
                match_reason='Exact references and local semantic context agree.' if names else 'Specific wording and local semantic context agree.',
                field_scope='unconfirmed',grounding_version=3,evidence_origin='Saved source passage',
                discovery_route='folder_source',target_report_ids=self.docs[right['key']]['reports'],
                supplied_source=doc.supplied_source,source_role=doc.historical_source_type,
                new_to_folder=False,boundary=assertion,
                question='Compare '+direction+' in '+left['title']+' and '+right['title']+'. Check the cited passages and distinguish description, interpretation, and evidence of influence.',
                vocabulary=[],citation=None,coverage=dict(status=doc.status,**doc.extraction)))
            if len(chosen) == limit: break
        return chosen

    def attach(self, result, connections):
        """Prefer indexed evidence over a less precise duplicate folder edge."""
        indexed_pairs = {frozenset((source_identity(b['url']),source_identity(b['source_anchor']['url']))) for b in connections}
        others = [b for b in result['bridges'] if not (b.get('discovery_route') == 'folder_source' and
                  frozenset((source_identity(b['url']),source_identity(b.get('source_anchor',{}).get('url','')))) in indexed_pairs)]
        filtered = []
        for bridge in others:
            anchor = bridge.get('source_anchor') or {}
            context = (specific_terms(anchor.get('excerpt','')) & specific_terms(bridge['excerpt'])) - specific_terms(bridge.get('mechanism','')) - CONTEXT_NOISE
            context = {t for t in context if not t.isdigit()}
            if (len(context) < 2 or bibliographic_excerpt(bridge['excerpt']) or bibliographic_excerpt(anchor.get('excerpt',''))):
                continue
            filtered.append(bridge)
        self.audit['discarded_weak_context'] = len(others)-len(filtered)
        others = filtered
        # Reserve space for external discoveries while retaining multiple links
        # from one source when they involve distinct evidence.
        external = [b for b in others if b.get('new_to_folder')]
        joint = [b for b in external if b.get('intersection')]
        first = connections[:max(12,24-len(external))]
        result['bridges'] = joint + first + [b for b in external if b not in joint] + [b for b in others if b not in external] + connections[len(first):]
        result['bridges'], result['quality_review'] = curate(result['bridges'],self.focus,[v['doc'] for v in self.docs.values()])
        review=result['quality_review']
        review['eligible']=len(result['bridges'])
        result['bridges']=result['bridges'][:24]
        review['retained']=len(result['bridges'])
        review['capacity_deferred']=review['eligible']-review['retained']
        for bridge in result['bridges']:
            anchor = bridge.get('source_anchor') or {}
            if not anchor.get('provenance'):
                anchor['provenance'] = self.locate(anchor.get('url',''),anchor.get('excerpt','')) or dict(locator='Retrieved excerpt; page unavailable',material_kind='unclassified_text')
            if not bridge.get('provenance'):
                bridge['provenance'] = self.locate(bridge['url'],bridge['excerpt']) or dict(locator='Retrieved abstract' if bridge.get('evidence_origin')=='OpenAlex abstract' else 'Retrieved excerpt; page unavailable',material_kind='unclassified_text')
            bridge.setdefault('evidence_pair',[anchor,dict(title=bridge['title'],url=bridge['url'],excerpt=bridge['excerpt'],provenance=bridge['provenance'],source_role=bridge.get('source_role','unclassified'),supplied_source=bridge.get('supplied_source',{}))])
        result['passage_index'] = dict(**self.audit, coverage=self.coverage)
        result['evidence_version'] = INDEX_VERSION
        result['audit'].update(folder_connections=sum(b.get('discovery_route')=='folder_source' for b in result['bridges']),
            indexed_connections=sum(b.get('mechanism_id')=='passage-index' for b in result['bridges']),supported_leads=sum(b['evidence_tier']=='supported' for b in result['bridges']),
            tentative_leads=sum(b['evidence_tier']=='tentative' for b in result['bridges']),
            new_sources=sum(bool(b.get('new_to_folder')) for b in result['bridges']),
            joint_discoveries=sum(bool(b.get('intersection')) for b in result['bridges']))
        result['audit']['accepted_web_leads'] = sum(b.get('discovery_route') in {'web_search','source_link'} for b in result['bridges'])
        result['warnings'].append(f"Passage coverage: {self.audit['passages']} passages indexed from captured source text; {self.audit['semantic_passages']} compared locally. Unread pages, images, and unavailable full text are not evidence. Passage roles are tentative.")
        if result['bridges']:
            result['warnings'] = [w for w in result['warnings'] if not w.startswith(('No candidate passed','No readable source passage','The available passages did not support'))]
        return result


def retrieve_from_leaf(index, seed, question, encoder, progress=lambda message:None, aliases=()):
    """Selected-leaf retrieval over this existing index, independent of map edges.

    All eligible text receives lexical scoring. A source-balanced semantic sample
    is disclosed, and the strongest exact seed passage anchors each candidate.
    Retrieval thresholds select material for inspection, never establish support.
    """
    eligible=[r for r in index.records if index.eligible(r)]
    anchors=[r for r in eligible if seed in index.docs[r['key']]['reports']]
    candidates=[r for r in eligible if seed not in index.docs[r['key']]['reports']]
    if not anchors or not candidates:
        return [],dict(eligible=len(eligible),seed_passages=len(anchors),semantic_passages=0,reason='No eligible captured passages on both sides.')
    from hypothesis import concept_terms, propositions
    terms={r['id']:concept_terms(r['excerpt'],aliases) for r in eligible}
    frequency=Counter(t for r in eligible for t in terms[r['id']])
    weights={t:math.log(1+len(eligible)/n) for t,n in frequency.items()}
    query=concept_terms(question,aliases)
    def weighted(ts):return sum(weights.get(t,1) for t in ts)
    def lexical(a,b):
        x,y=terms[a['id']],terms[b['id']]
        return weighted(x&y)/max(1,math.sqrt(weighted(x)*weighted(y)))
    # Select source-balanced seed windows; a long early PDF cannot take all slots.
    def balanced(records,priority,limit):
        groups=defaultdict(list)
        for r in records:groups[r['key']].append(r)
        groups=[sorted(rows,key=lambda r:(-priority(r),r['id'])) for rows in groups.values()]
        selected=[]
        for offset in range(max(map(len,groups),default=0)):
            for rows in groups:
                if offset<len(rows):selected.append(rows[offset])
                if len(selected)>=limit:return selected
        return selected
    anchors=balanced(anchors,lambda r:weighted(terms[r['id']]&query),24)
    lex={r['id']:max(lexical(a,r) for a in anchors) for r in candidates}
    selected=balanced(candidates,lambda r:lex[r['id']],SEMANTIC_LIMIT-len(anchors)-1)
    texts=list(dict.fromkeys([question]+[r['excerpt'] for r in anchors+selected]))
    progress(f'Hunting through {len(candidates)} candidate passages; comparing {len(selected)} semantically on this computer')
    vectors=encoder(texts);lookup={t:np.asarray(vectors[i]) for i,t in enumerate(texts)}
    progress('Semantic comparison complete; checking passage context and duplicate evidence')
    matrix=np.array([lookup[a['excerpt']] for a in anchors]);q=lookup[question]
    matches=[];excluded=Counter();document_copies={}
    for r in selected:
        similarities=matrix@lookup[r['excerpt']]
        # Lexical and contextual scores jointly choose the anchor, not the title.
        pairs=[(.75*float(similarities[i])+.25*lexical(a,r),i) for i,a in enumerate(anchors)]
        _,pos=max(pairs);a=anchors[pos];semantic=float(similarities[pos]);overlap=lexical(a,r)
        query_match=float(q@lookup[r['excerpt']]);common=terms[a['id']]&terms[r['id']]
        if normalized(a['excerpt'])==normalized(r['excerpt']) or copied_passages(a['excerpt'],r['excerpt']):
            excluded['copied_passage']+=1;continue
        pair=(a['key'],r['key'])
        if pair not in document_copies:
            document_copies[pair]=copied_passages(index.docs[a['key']]['doc'].text,index.docs[r['key']]['doc'].text)
        if document_copies[pair]:
            excluded['copied_document']+=1;continue
        pa,pb=propositions(a['excerpt'],aliases),propositions(r['excerpt'],aliases)
        mechanisms=sorted({p['relation'] for p in pa}&{p['relation'] for p in pb})
        # A shared verb such as "increases" is not a shared mechanism. At lower
        # contextual similarity require concepts in matching relation roles;
        # scattered polysemous words elsewhere in the paragraph are inadequate.
        role_context=max((len(set(x['subject_terms'])&set(y['subject_terms']))+
                          len(set(x['object_terms'])&set(y['object_terms']))
                          for x in pa for y in pb if x['relation']==y['relation']),default=0)
        if semantic<.75 and (semantic<.68 or role_context<2):
            excluded['ambiguous_context']+=1;continue
        # Distant vocabulary requires a parsed mechanism AND some conceptual
        # anchor. No arbitrary distant match is manufactured to fill a quota.
        if semantic<.57 or query_match<.35 or (len(common)<2 and not (mechanisms and common and semantic>=.68)):
            excluded['weak_retrieval_context']+=1;continue
        if overlap<.08 and not (mechanisms and semantic>=.68):
            excluded['weak_mechanism_context']+=1;continue
        score=.60*semantic+.25*overlap+.15*max(0,query_match)
        matches.append(dict(anchor=a,target=r,score=score,semantic=semantic,lexical=overlap,
                            question_similarity=query_match,mechanisms=mechanisms,role_context=role_context,common=sorted(common)))
    return sorted(matches,key=lambda m:(-m['score'],m['target']['id'])),dict(
        eligible=len(eligible),seed_passages=len(anchors),candidate_passages=len(candidates),
        semantic_passages=len(selected),semantic_limit=SEMANTIC_LIMIT,lexical_passages=len(candidates),
        semantic_omitted=len(candidates)-len(selected),excluded=dict(excluded),
        note='Retrieval relevance is not evidentiary support; semantic coverage can be sampled.')
