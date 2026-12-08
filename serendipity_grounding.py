"""Extractive, topic-specific evidence checks for local Serendipity discovery.

No discipline taxonomy or generated translations. A lead needs specific language
in two source passages, additional shared context, and local semantic agreement.
"""
import re
from source_quality import passage_issue, phrase_quality

from research_trails import STOP, WORD, NOISE
from search_intent import SearchIntent, groups, stem, terms

GENERIC = set('model models modeling modelling method methods approach approaches system systems framework frameworks process processes data information knowledge theory theoretical concept concepts complex complexity general particular important main large small higher lower high low time present potential novel application applications technique techniques performance effective effectiveness effect effects relationship relationships'.split())
PHRASE_STOP = STOP | set('them themselves us him her hers his itself according shifted shift shifting attributed attribute attributing avoid avoiding avoided external internal structuring structures structure maintain maintaining maintained regulates regulate regulated governs govern governed depends dependent depends despite although rather together either neither thus hence whereby whose whom whatever whenever overall always often sometimes also even yet still now previously subsequently currently generally specifically particularly mainly namely similarly consequently finally latter former suchlike'.split())
PHRASE_STOP |= {'relative','regarding','concerning','towards','thereby','thereof','therein','indeed','whether','via','reads','writes','argues','says'}
PHRASE_STOP |= {'rely','relies','relying','respond','responds','responding','limit','limits','limiting','involve','involves','involving','alter','alters','release','releases','carry','carries'}
PHRASE_STOP |= {'links','selected','selects','get','gets','got','though','like'}


def specific_terms(value):
    return {stem(w) for w in terms(value) if w not in STOP and w not in GENERIC and len(w)>2}


def phrase_in(phrase, value):
    # Check the actual passage, not the provider's keyword expansion or title.
    words = re.findall(r'[^\W_]+', phrase.lower())
    return bool(words) and bool(re.search(r'(?<!\w)'+r'[\s\-–—]+'.join(map(re.escape,words))+r'(?!\w)',value,re.I))


def topic_match(problem, passage, mode='subject'):
    intent=SearchIntent(mode=mode,focus=problem)
    wanted=groups(intent,problem)
    if mode=='subject':
        wanted=[g for g in wanted if any(w not in STOP for w in g)]
    present=set(terms(passage))
    hits=sum(any((phrase_in(w.strip('"'),passage) if ' ' in w or w.startswith('"') else w in present) for w in g) for g in wanted)
    # Words mode retains every requested keyword/quoted phrase. Subject mode
    # allows vocabulary variation but cannot pass solely on embedding similarity.
    required=1 if mode=='words' or len(wanted)<=4 else .65
    return bool(wanted) and hits>=min(2,len(wanted)) and hits/len(wanted)>=required


def seed_match(problem, title, passage, mode='subject'):
    if topic_match(problem,passage,mode):
        return 'passage'
    # A paper's title can supply its setting while the passage describes the
    # method. Words mode remains literal; no missing subject is guessed.
    if (mode=='subject' and topic_match(problem,title+'\n'+passage,mode)
        and len(specific_terms(problem) & specific_terms(passage))>=2):
        return 'title_and_passage'
    return ''


def source_windows(text, question=''):
    """Sentence-aligned evidence windows; include later sections, not just intros."""
    sentences=[s.strip() for s in re.split(r'(?<=[.!?])\s+|\n\s*\n',text) if s.strip()]
    result=[]
    offset=0
    for index,sentence in enumerate(sentences):
        start=text.find(sentence,offset)
        if start<0:
            continue
        offset=start+len(sentence)
        end=offset
        # Preserve the exact substring including its original whitespace.
        for following in sentences[index+1:][:2]:
            candidate=text.find(following,end)
            if candidate<0 or candidate+len(following)-start>900:
                break
            end=candidate+len(following)
        value=text[start:min(end,start+1100)].strip()
        if len(value)>=90 and not NOISE.search(value) and passage_issue(value,question) not in ({'navigation_only','catalogue_list','fictional_setting'} if question else {'navigation_only','catalogue_list'}):
            result.append(value)
    result = list(dict.fromkeys(result))
    if len(result) <= 180:
        return result
    if question:
        wanted = specific_terms(question)
        # Imported books may have long editorial prefaces. Select topical windows
        # across the captured text before the embedding budget is applied.
        return sorted(result, key=lambda passage: len(wanted & specific_terms(passage)), reverse=True)[:180]
    # Without a question, spread inspection over the complete captured text.
    return [result[round(i * (len(result)-1) / 179)] for i in range(180)]


def extract_leads(seeds, problem, limit=5):
    """Pick phrases present in topical evidence, never from preset field lists."""
    records={}
    topic=specific_terms(problem)
    for seed in seeds:
        value=seed['excerpt']
        if passage_issue(value,problem):continue
        chunks=[]; chunk=[]
        for word in WORD.finditer(value):
            gap=value[chunk[-1].end():word.start()] if chunk else ''
            if word.group().lower() in PHRASE_STOP or len(word.group())<3 or (chunk and re.search(r'[^\s-]',gap)):
                if chunk: chunks.append(chunk)
                chunk=[]
            if word.group().lower() not in PHRASE_STOP and len(word.group())>=3:
                chunk.append(word)
        if chunk: chunks.append(chunk)
        phrases=[]
        for chunk in chunks:
            if 2<=len(chunk)<=4:
                phrases.append(chunk)
            elif len(chunk)>4:
                # Long technical noun groups previously disappeared entirely.
                phrases.extend(chunk[i:i+3] for i in range(min(len(chunk)-2,6)))
        for chunk in phrases:
            phrase=value[chunk[0].start():chunk[-1].end()]
            words=specific_terms(phrase)
            if not phrase_quality(phrase) or not words or (words<=topic and len(words)/max(1,len(topic))>=.75) or len(phrase)>75: continue
            key=phrase.lower()
            record=records.setdefault(key,dict(phrase=phrase,seeds=[],urls=set(),hits=0))
            record['hits']+=1
            if seed not in record['seeds']: record['seeds'].append(seed)
            record['urls'].add(seed['url'])
    def score(record):
        # Overlapping windows from one document are not independent support.
        return (min(3,len(record['urls']))*2
                +max(s['similarity'] for s in record['seeds'])
                +min(3,len(specific_terms(record['phrase'])))*.25
                +len(specific_terms(record['phrase']) & topic)*.4)
    ranked=list(records.values())
    selected=[]; used=[]; covered=set()
    while ranked:
        # Give unrepresented source evidence a search turn without lowering the
        # passage checks applied to anything the search subsequently retrieves.
        item=max(ranked,key=lambda r:score(r)+min(2,len(r['urls']-covered))*2)
        ranked.remove(item)
        words=set(terms(item['phrase']))
        if any(len(words & old)/max(1,len(words|old))>=.5 for old in used): continue
        selected.append(dict(id=str(len(selected)),phrase=item['phrase'],seeds=item['seeds'][:3],
                             query='"'+item['phrase']+'"'))
        used.append(words)
        covered.update(item['urls'])
        if len(selected)>=limit: break
    return selected


def contextual_query(lead):
    """Disambiguate public-web phrases using words present in their own evidence.

    Scholarly phrase searches remain broad; this adds no generated terminology.
    """
    phrase_words=specific_terms(lead['phrase'])
    for seed in lead['seeds']:
        context=specific_terms(seed['excerpt'])-phrase_words
        question=seed.get('question') or seed.get('original_question','')
        qualifiers=[]
        for word in terms(question):
            if stem(word) in context and word not in qualifiers:
                qualifiers.append(word)
            if len(qualifiers)==2:break
        if qualifiers:return lead['query']+' '+' '.join(qualifiers)
    return lead['query']


def grounded_leads(leads, encoder):
    """Check the sentence containing a clue, not just its surrounding page.

    A topical page can contain unrelated reader comments and sidebar prose.
    The sentence stays extractive and the original passage remains unchanged.
    """
    candidates=[]
    for lead in leads:
        for seed in lead['seeds']:
            question=seed.get('question') or seed.get('original_question','')
            sentences=[s for s in re.split(r'(?<=[.!?])\s+|\n',seed['excerpt']) if phrase_in(lead['phrase'],s)]
            candidates.append((lead,seed,question,sentences))
    texts=list(dict.fromkeys(t for _,_,q,sentences in candidates if q for t in [q]+sentences))
    if not texts:return leads
    vectors=encoder(texts);lookup={t:vectors[i] for i,t in enumerate(texts)}
    accepted={}
    for lead,seed,question,sentences in candidates:
        if not question or any(float(lookup[s]@lookup[question])>=.43 for s in sentences):
            accepted.setdefault(id(lead),[]).append(seed)
    return [dict(lead,seeds=accepted[id(lead)]) for lead in leads if id(lead) in accepted]


def shared_context(phrase, source, target):
    return sorted((specific_terms(source) & specific_terms(target))-specific_terms(phrase))


def supported_pair(phrase, source, target, query_similarity, source_similarity):
    return bool(assess_pair(phrase,source,target,query_similarity,source_similarity))


def phrase_overlap(phrase, target):
    wanted=specific_terms(phrase)
    common=wanted & specific_terms(target)
    return len(common)>=2 and len(common)/max(1,len(wanted))>=.66


def assess_pair(phrase, source, target, query_similarity, source_similarity):
    if not phrase_in(phrase,source):
        return None
    exact=phrase_in(phrase,target)
    overlap=phrase_overlap(phrase,target)
    context=shared_context(phrase,source,target)
    if not (exact or overlap):
        if query_similarity>=.50 and source_similarity>=.78 and len(context)>=4:
            return dict(tier='tentative',match_type='semantic_context',reason='The passages share several specific context terms and strong local semantic similarity, but do not repeat the starting phrase. The conceptual connection needs checking.')
        return None
    if exact and query_similarity>=.52 and source_similarity>=.68 and (len(context)>=2 or (len(context)==1 and source_similarity>=.8)):
        return dict(tier='supported',match_type='exact_phrase',reason='The same phrase and additional context occur in both passages.')
    # A tentative lead still requires lexical evidence AND stronger agreement
    # with the source passage. Distance from the original question is explicit.
    if query_similarity>=.45 and source_similarity>=.72 and len(context)>=2:
        return dict(tier='tentative',match_type='exact_phrase' if exact else 'related_wording',
            reason='The source passages share specific language and context, but the link to the full question needs closer checking.' if exact else 'Specific terms occur in different wording in the two passages. Check that their definitions and uses agree.')
    return None
