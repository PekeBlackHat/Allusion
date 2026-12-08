"""Extractive, reviewable propositions. No generated facts or automatic verdicts.

Quotation fidelity, relation matching, entity identity and independence are
separate channels. The conservative clause recognizer is not a general NLI model.
"""
from copy import deepcopy
from hashlib import sha256
import re
import unicodedata

from historical_sources import source_identity
from research_retrieval import words, lexical_variant
from source_quality import copied_passages, passage_issue

VERSION=1
PREDICATES={
    'increase':r'increas(?:e[sd]?|ing)|rais(?:e[sd]?|ing)|enhanc(?:e[sd]?|ing)|promot(?:e[sd]?|ing)|amplif(?:y|ies|ied)',
    'decrease':r'decreas(?:e[sd]?|ing)|reduc(?:e[sd]?|ing)|lower(?:s|ed|ing)?|inhibit(?:s|ed|ing)?|suppress(?:es|ed|ing)?',
    'cause':r'caus(?:e[sd]?|ing)|produc(?:e[sd]?|ing)|generat(?:e[sd]?|ing)|induc(?:e[sd]?|ing)|driv(?:e[sn]?|ing)',
    'require':r'requir(?:e[sd]?|ing)|depend(?:s|ed|ing)? on|rel(?:y|ies|ied) on',
    'prevent':r'prevent(?:s|ed|ing)?|block(?:s|ed|ing)?|imped(?:e[sd]?|ing)',
    'regulate':r'regulat(?:e[sd]?|ing)|control(?:s|led|ling)?|modulat(?:e[sd]?|ing)|limit(?:s|ed|ing)?',
    'transfer':r'transfer(?:s|red|ring)?|transmit(?:s|ted|ting)?|transport(?:s|ed|ing)?|carr(?:y|ies|ied)|convey(?:s|ed|ing)?',
    'represent':r'represent(?:s|ed|ing)?|depict(?:s|ed|ing)?|portray(?:s|ed|ing)?|symboliz(?:e[sd]?|ing)|describ(?:e[sd]?|ing)',
    'associate':r'associat(?:e[sd]?|ing) with|correlat(?:e[sd]?|ing) with|link(?:s|ed|ing)? to',
    'protect':r'protect(?:s|ed|ing)?|preserv(?:e[sd]?|ing)',
    'restore':r'restor(?:e[sd]?|ing)|repair(?:s|ed|ing)?',
}
RELATION=re.compile(r'\b(?P<predicate>'+ '|'.join('(?:'+p+')' for p in PREDICATES.values())+r')\b',re.I)
NEGATION=re.compile(r'\b(?:not|never|neither|no evidence|failed to|fails to|without)\b',re.I)
HEDGE=re.compile(r'\b(?:may|might|could|possibly|hypothes\w*|suggest\w*|propos\w*|potential\w*)\b',re.I)
GENERIC=set('study studies research researchers paper papers article authors author society people context finding findings result results book books chapter section data evidence work shows show suggests suggest presents present accounts examples'.split())


def normalized(text):return ' '.join(unicodedata.normalize('NFKC',str(text)).split())


def concept_terms(text, aliases=()):
    text=normalized(text).casefold()
    for i,group in enumerate(aliases):
        for variant in sorted(group,key=len,reverse=True):
            text=re.sub(r'(?<!\w)'+re.escape(normalized(variant).casefold())+r'(?!\w)',' alias'+str(i)+' ',text)
    return {lexical_variant(w) for w in words(text) if w not in GENERIC and not w.isdigit()}


def sentences(text):
    # Retain the source's exact characters, including punctuation, for provenance.
    return [m.group().strip() for m in re.finditer(r'[^.!?]+(?:[.!?](?=\s|$)|$)',text) if 35<=len(m.group().strip())<=700]


def propositions(text, aliases=()):
    output=[]
    for sentence in sentences(text):
        if passage_issue(sentence):continue
        # A caption spliced into a broken PDF line is not a complete clause.
        if re.search(r'-\s*\n\s*(?:Figure|Fig\.|Table)\s+\d',sentence,re.I):continue
        # Equivalent wording is supplied explicitly; it is not invented translation.
        parse=sentence
        for group in aliases:
            for variant in sorted(group[1:],key=len,reverse=True):
                parse=re.sub(r'(?<!\w)'+re.escape(variant)+r'(?!\w)',group[0],parse,flags=re.I)
        for match in RELATION.finditer(parse):
            left=parse[:match.start()].strip(' ,:;-');right=parse[match.end():].strip(' ,:;-.')
            # Relation words also occur as nouns: "a degree of control" must
            # not become "degree controls ..." in the structured hypothesis.
            if re.search(r'\b(?:of|for|under|in|with|the|a|an)$',left,re.I):continue
            # Passive voice reverses the surface order, not the causal direction.
            # Without an explicit agent, keep the source as a lead rather than
            # inventing an actor for a structured relation.
            passive=bool(re.search(r'\b(?:is|are|was|were|be|been)(?:\s+(?:not|never))?$',left,re.I)) and match['predicate'].lower().endswith(('ed','en'))
            if passive:
                agent=re.match(r'^by\s+(.+)$',right,re.I)
                if not agent:continue
                left,right=agent[1],re.sub(r'\s+\b(?:is|are|was|were|be|been)\b.*$','',left,flags=re.I)
            left=re.sub(r'\b(?:does|do|did|is|are|was|were|has|have|had|can|may|might|could|not|never)\b','',left,flags=re.I).strip()
            if not left or not right or len(words(left))>22:continue
            subject=concept_terms(left,aliases);obj=concept_terms(right,aliases)
            if not subject or not obj or len(subject|obj)<2:continue
            if left.casefold() in {'it','this','that','they','these','those','we','he','she'}:continue
            family=next(k for k,p in PREDICATES.items() if re.fullmatch(p,match['predicate'],re.I))
            output.append(dict(quote=sentence,subject=left,relation=family,predicate=match['predicate'],object=right,
                negated=bool(NEGATION.search(parse)),qualified=bool(HEDGE.search(parse)),
                subject_terms=sorted(subject),object_terms=sorted(obj),language_basis='explicit_aliases' if parse!=sentence else 'surface_text'))
            break
    return output


def identity_entities(side):
    metadata=side.get('supplied_source') or {};out=[]
    for kind,key in [('person','orcid'),('organization','ror'),('publication','doi')]:
        value=metadata.get(key)
        if value:out.append(dict(kind=kind,label=metadata.get('author') or side.get('title',''),identifier=str(value).casefold(),status='identifier_supplied'))
    authors=metadata.get('authors') or metadata.get('author') or []
    if isinstance(authors,str):authors=[authors]
    for author in authors:
        if isinstance(author,dict):
            out.append(dict(kind='person',label=author.get('name',''),identifier=author.get('orcid',''),status='identifier_supplied' if author.get('orcid') else 'name_only'))
        elif isinstance(author,str):out.append(dict(kind='person',label=author,identifier='',status='name_only'))
    return out


def entity_resolution(left,right,clue=''):
    a=identity_entities(left);b=identity_entities(right);conflicts=[];confirmed=[]
    for x in a:
        for y in b:
            if x['kind']!=y['kind']:continue
            if x['identifier'] and y['identifier']:
                if x['identifier']==y['identifier']:confirmed.append(dict(left=x,right=y,basis='same_persistent_identifier'))
                elif normalized(x['label']).casefold()==normalized(y['label']).casefold():conflicts.append('Same name has conflicting persistent identifiers.')
    # Only diagnose a name-based bridge; a shared surname never resolves identity.
    clue=normalized(clue)
    if clue and re.search(r'[A-ZÀ-Þ]',clue):
        pattern=re.compile(r'\b([A-ZÀ-Þ][\w-]+)\s+'+re.escape(clue)+r'\b')
        names=[]
        for side,entities in [(left,a),(right,b)]:
            body=' '.join([side.get('title',''),side.get('excerpt','')]+[e['label'] for e in entities])
            names.append({m[1].casefold() for m in pattern.finditer(body) if m[1].casefold() not in {'the','by','professor','dr'}})
        if names[0] and names[1] and not names[0]&names[1]:conflicts.append('Shared surname, different given names; identity is unresolved.')
    return dict(entities=a+b,confirmed=confirmed,conflicts=conflicts,status='conflict' if conflicts else 'identifier_match' if confirmed else 'unresolved',
                note='Names, title overlap, organizations and source hostnames alone do not establish identity.')


def fidelity(quote,documents,url):
    if not quote or not quote.strip():return dict(status='empty_quote',verified=False)
    key=source_identity(url)
    matching=[d for d in documents if key in {source_identity(d.url),source_identity(d.resolved_url or d.url)}]
    if not matching:return dict(status='capture_unavailable',verified=False)
    for doc in matching:
        for page in doc.text_pages or [{'text':doc.text,'page':None}]:
            at=page['text'].find(quote)
            if at>=0:return dict(status='exact_captured_quote',verified=True,url=doc.url,page=page.get('page'),start=at,end=at+len(quote),capture_kind=doc.supplied_source.get('capture_kind','saved_text'),capture_sha256=sha256(page['text'].encode()).hexdigest())
    return dict(status='quote_not_found',verified=False)


def build(branch,documents=(),profile=None):
    profile=profile or {};aliases=profile.get('aliases',[])
    left=branch.get('source_anchor') or {};right=branch
    clue=branch.get('mechanism') or branch.get('direction','')
    entities=entity_resolution(left,right,clue)
    options=[propositions(s.get('excerpt',''),aliases) for s in (left,right)]
    reasons=[];chosen=[]
    for i,rows in enumerate(options):
        if not rows:reasons.append('No complete, grounded relation clause on side '+str(i+1)+'.');chosen.append(None)
        else:
            wanted=concept_terms(clue,aliases)
            chosen.append(max(rows,key=lambda p:(len(wanted & concept_terms(p['quote'],aliases)),len(set(p['subject_terms'])|set(p['object_terms'])))))
    distinct=bool(left.get('url') and right.get('url') and source_identity(left['url'])!=source_identity(right['url']))
    dependent=not distinct or copied_passages(left.get('excerpt',''),right.get('excerpt',''))
    if dependent:reasons.append('Originating evidence is the same source or substantially copied.')
    if entities['conflicts']:reasons.extend(entities['conflicts'])
    if re.fullmatch(r'[\d\W]+',clue or ''):reasons.append('Incidental numerical reference is not a research relationship.')
    common=[];kind='unresolved_comparison'
    if all(chosen):
        a,b=chosen;common=sorted((set(a['subject_terms'])|set(a['object_terms']))&(set(b['subject_terms'])|set(b['object_terms'])))
        if a['relation']==b['relation']:
            kind='structural_analogy'
            if len(set(a['subject_terms'])&set(b['subject_terms']))>=1 and len(set(a['object_terms'])&set(b['object_terms']))>=1:kind='proposition_comparison'
        elif common:kind='contextual_comparison'
        if not common:reasons.append('No specific conceptual anchor connects the extracted propositions.')
    quotes=[]
    for side,p in zip((left,right),chosen):
        if p:quotes.append(dict(url=side.get('url',''),title=side.get('title',''),proposition=p,quotation=fidelity(p['quote'],documents,side.get('url',''))))
    if any(not q['quotation']['verified'] for q in quotes):reasons.append('An originating quotation still needs its captured source.')
    actionable=not reasons and len(quotes)==2
    statement=('Test whether the relation described in “'+chosen[0]['quote']+'” and “'+chosen[1]['quote']+'” holds under comparable conditions.') if all(chosen) else 'Clarify the source propositions before investigating this connection.'
    hypothesis=dict(version=VERSION,id=sha256((branch.get('id','')+statement).encode()).hexdigest()[:16],branch_id=branch.get('id',''),
        statement=statement,concepts=[dict(subject=p['subject'],relation=p['relation'],object=p['object']) for p in chosen if p],
        origins=quotes,entity_resolution=entities,proposed_relationship=kind,mechanism=[p['relation'] for p in chosen if p],
        significance='Tests whether '+', '.join(common[:6])+' describes a substantive shared relationship rather than common wording.' if common else 'Research significance cannot yet be grounded in both passages.',
        supporting_evidence=['A substantive passage addressing each complete proposition.','An independent source with matching entities, scope, chronology and relation direction.'],
        alternatives=['Shared terminology without a shared process.','Common upstream source or author rather than independent corroboration.','Different populations, periods or boundary conditions.'],
        counterevidence=['Evidence of reversed direction, null results, incompatible chronology or a different entity.'],
        constraints=dict(project_context=profile.get('context',''),observed_dates=[re.findall(r'\b(?:1[0-9]{3}|20[0-9]{2})\b',p['quote']) for p in chosen if p],note='Dates mentioned in a passage are observations, not inferred event dates or causal chronology.'),
        verification_status='proposed',actionable=actionable,priority=8 if actionable and kind=='proposition_comparison' else 6 if actionable else 0,
        gaps=reasons,origin_independence='dependent_or_related' if dependent else 'unconfirmed',shared_concepts=common)
    hypothesis['queries']=queries(hypothesis,aliases)
    return hypothesis


def queries(hypothesis,aliases=()):
    if not hypothesis['actionable']:return []
    rows=[]
    for origin in hypothesis['origins']:
        p=origin['proposition']
        # Keep full concepts and the relation, not an isolated phrase or title.
        core=normalized(p['quote'])
        if len(core)>700:continue
        for purpose,suffix in [('corroboration','independent study evidence'),('counterevidence','null result contradictory evidence'),('primary_documentation','original data primary source'),('alternative','alternative explanation boundary conditions')]:
            query=core+' '+suffix
            rows.append(dict(query=query,purpose=purpose,origin_url=origin['url'],capable=True,basis='Contains the source subject, relation and outcome; addresses '+purpose.replace('_',' ')+'.'))
    # One direction per purpose before repeating a side, under existing budgets.
    return sorted(rows,key=lambda r:['corroboration','counterevidence','primary_documentation','alternative'].index(r['purpose']))


def assess(proposition,doc,aliases=(),semantic_similarity=None,independence=None):
    """Conservative role/polarity matching; embeddings only rank relevance."""
    available=doc.status in ('ok','thin_text') and bool(doc.text)
    result=dict(status='insufficient_evidence',provisional=True,verification_status='unverified',
        quotation_fidelity='not_assessed',semantic_relevance=semantic_similarity,
        independence=independence or dict(status='unconfirmed'),direct_documentation='requires_review',
        structural_analogy=False,contradiction=False,passage=None,reasons=[])
    if not available:result['reasons']=['Evidence is inaccessible or not captured.'];return result
    target=proposition if isinstance(proposition,dict) else next(iter(propositions(proposition,aliases)),None)
    if not target:result['reasons']=['No unambiguous relation clause; manual interpretation required.'];return result
    best=None
    for candidate in propositions(doc.text,aliases):
        s=set(target['subject_terms']);o=set(target['object_terms']);cs=set(candidate['subject_terms']);co=set(candidate['object_terms'])
        coverage=(len(s&cs)/max(1,len(s)),len(o&co)/max(1,len(o)))
        roles=min(coverage)>=.65
        opposite={target['relation'],candidate['relation']}=={'increase','decrease'}
        same=target['relation']==candidate['relation']
        numeric=lambda q:set(re.findall(r'\b\d+(?:\.\d+)?%?\b',q))
        scope_conflict=bool(numeric(target['quote']) and numeric(candidate['quote']) and numeric(target['quote'])!=numeric(candidate['quote']))
        scope=lambda q:[concept_terms(m[1],aliases) for m in re.finditer(r'\b(?:in|among|under|during|after|before)\s+([^,.;]+)',q,re.I)]
        target_scope=scope(target['quote']);candidate_scope=scope(candidate['quote'])
        if target_scope and candidate_scope and not all(any(s==c for c in candidate_scope) for s in target_scope):scope_conflict=True
        capitals=lambda p:set(re.findall(r'\b[A-ZÀ-Þ][\w-]+',p))
        names=capitals(target['subject'])
        if len(names)>=2 and not {x.casefold() for x in names}<=set(words(candidate['subject'])):scope_conflict=True
        status='insufficient_evidence'
        if roles and (same or opposite) and not scope_conflict:
            status='provisional_contradiction' if (opposite != (target['negated']!=candidate['negated'])) else 'provisional_support'
            if target['qualified']!=candidate['qualified']:status='insufficient_evidence'
        score=(status!='insufficient_evidence',min(coverage))
        if best is None or score>best[0]:best=(score,status,candidate,scope_conflict,coverage)
    if best:
        _,status,candidate,conflict,coverage=best
        result.update(status=status,quotation_fidelity='exact_captured_quote',passage=dict(quote=candidate['quote'],location=fidelity(candidate['quote'],[doc],doc.url)),
                      contradiction=status=='provisional_contradiction',role_coverage=list(coverage),
                      structural_analogy=candidate['relation']==target['relation'] and status=='insufficient_evidence')
        if conflict:result['reasons'].append('Numerical or temporal constraints differ; comparison needs review.')
        if status=='provisional_support' and result['independence'].get('status')=='dependent_or_related':
            result['status']='dependent_support';result['reasons'].append('Related evidence cannot be counted as independent corroboration.')
    result['reasons'].append('Role and predicate matching is provisional; review entities, context, study design and the original document. Semantic similarity alone never establishes support.')
    return result


def attach(mapping,documents=(),profile=None):
    for branch in mapping.get('bridges',[]):branch['hypothesis']=build(branch,documents,profile)
    mapping['hypothesis_audit']=dict(version=VERSION,total=len(mapping.get('bridges',[])),actionable=sum(b['hypothesis']['actionable'] for b in mapping.get('bridges',[])),
        note='Existing map leads are preserved. Only grounded, substantive hypotheses receive automatic investigative queries; all assessments remain provisional.')
    return mapping


def evidence_windows(claim,doc,aliases=()):
    """Contiguous exact windows; a complete short capture is additional context."""
    chunks=[];complete=[]
    for page in doc.text_pages or [{'text':doc.text,'page':None}]:
        body=page['text']
        if 30<=len(body.strip())<=3500 and not passage_issue(body):complete.append(body.strip())
        matches=list(re.finditer(r'[^.!?]+(?:[.!?](?=\s|$)|$)',body))
        for width in (1,2):
            for i in range(len(matches)-width+1):
                quote=body[matches[i].start():matches[i+width-1].end()].strip()
                if 30<=len(quote)<=1800 and not passage_issue(quote):chunks.append(quote)
    chunks=list(dict.fromkeys(chunks));terms=concept_terms(claim,aliases)
    ranked=sorted(chunks,key=lambda c:len(terms&concept_terms(c,aliases)),reverse=True)
    return list(dict.fromkeys(complete[:2]+ranked[:10]+chunks[:4]))[:16]


def assess_semantically(proposition,doc,aliases=(),independence=None,predictor=None,cache=None):
    """Traceable provisional classification, quotation and compatibility channels."""
    from nli_local import predict,MODEL,REVISION,WEIGHTS,CACHE_ID
    from evidence_decision import classify,aggregate,validate_prediction,scaled_scores,CALIBRATION_ID,TEMPERATURE
    predictor=predictor or predict;cache=cache if cache is not None else {}
    claim=proposition['quote'] if isinstance(proposition,dict) else proposition
    base=dict(status='insufficient_evidence',provisional=True,verification_status='unverified',human_review_status='not_reviewed',
        quotation_fidelity='not_assessed',semantic_relevance=None,independence=independence or dict(status='unconfirmed'),
        direct_documentation='requires_review',structural_analogy=False,contradiction=False,passage=None,reasons=[],
        assessment_method='local_multilingual_nli',model=MODEL,model_revision=REVISION,model_weights=WEIGHTS,
        calibration=dict(id=CALIBRATION_ID,temperature=TEMPERATURE,meaning='Limited NLI-class calibration, not probability of truth.'),
        decision=dict(label='abstain',reasons=['not_assessed']),contextual_compatibility=dict(status='not_assessed'),trace=[])
    if not claim or not claim.strip():
        base['decision']['reasons']=['empty_proposition'];base['reasons']=['No proposition was supplied.'];return base
    if doc.status not in ('ok','thin_text') or not doc.text:
        base['decision']['reasons']=['evidence_unavailable'];base['reasons']=['Evidence is inaccessible or not captured.'];return base
    selected=evidence_windows(claim,doc,aliases)
    if not selected:
        base['decision']['reasons']=['no_substantive_window'];base['reasons']=['No substantive captured passage is available to assess.'];return base
    try:
        pending=[];keys=[]
        for passage in selected:
            key=sha256((CACHE_ID+'|'+claim+'|'+passage).encode()).hexdigest();keys.append(key)
            if key not in cache:pending.append((key,passage))
        predictions=predictor([(passage,claim) for _,passage in pending]) if pending else []
        if len(predictions)!=len(pending):raise ValueError('Classifier result count does not match input count.')
        for (key,_),prediction in zip(pending,predictions):cache[key]=validate_prediction(prediction)
        for passage,key in zip(selected,keys):
            raw=validate_prediction(cache[key]);scores=scaled_scores(raw['scores']);decision=classify(dict(scores=scores,truncated=raw.get('truncated',False)))
            location=fidelity(passage,[doc],doc.url)
            # Evaluate compatibility on this exact assessed window. An unrelated
            # sentence elsewhere in the document cannot veto this comparison.
            window=deepcopy(doc);window.text=passage;window.text_pages=[]
            diagnostic=assess(proposition,window,aliases)
            scope_flags=[r for r in diagnostic['reasons'] if 'constraints differ' in r]
            base['trace'].append(dict(quote=passage,quotation=location,raw_scores=raw['scores'],scores=scores,decision=decision,
                truncated=raw.get('truncated',False),complete_capture=passage==doc.text.strip(),context_blocked=bool(scope_flags),context_flags=scope_flags))
    except Exception as exc:
        base['decision']['reasons']=['model_or_output_failure'];base['reasons']=['Local inference unavailable or invalid ('+type(exc).__name__+'); no rule-based verdict substituted.'];return base
    result=aggregate(base['trace']);base.update(status=result['status'],decision=result,windows_assessed=len(base['trace']))
    eligible=[w for w in base['trace'] if w['decision']['label']==result['label'] and w['quotation']['verified'] and not w['context_blocked'] and (result.get('basis')!='complete_capture' or w['complete_capture'])]
    chosen=max(eligible or base['trace'],key=lambda w:max(w['scores'].values()))
    base.update(passage=dict(quote=chosen['quote'],location=chosen['quotation']),quotation_fidelity=chosen['quotation']['status'],
                model_scores=chosen['scores'],raw_model_scores=chosen['raw_scores'],contradiction=result['label']=='contradiction',
                contextual_compatibility=dict(status='potential_mismatch' if chosen['context_blocked'] else 'not_established',flags=chosen['context_flags']))
    if result['label']=='entailment' and base['independence'].get('status')=='dependent_or_related':base['status']='dependent_support'
    counts={reason:sum(reason in w['decision']['reasons'] for w in base['trace']) for reason in ['score_below_threshold','margin_below_threshold','token_truncation']}
    base['abstention_audit']=dict(**counts,context_blocks=sum(w['context_blocked'] for w in base['trace']),quotation_failures=sum(not w['quotation']['verified'] for w in base['trace']))
    base['nli_thresholds']=dict(minimum_score=.85,minimum_margin=.5,note='Unchanged acceptance gates on temperature-scaled NLI class scores; not truth probabilities.')
    base['reasons']=['A confident neutral classification means this captured evidence does not resolve the proposition; abstention means the classifier could not decide.' if result['label']=='neutral' else
        'Captured passages yield a provisional comparison; human review, identity, scope, independence and direct documentation remain separate.']
    if result['label']=='abstain':base['reasons'].append('Decision withheld: '+', '.join(result['reasons'])+'. Inspect the per-window audit for thresholds, quotation and context checks.')
    return base
