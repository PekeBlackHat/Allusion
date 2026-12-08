"""Folder-only search hypotheses, with independently checked evidence on both sides."""
from collections import Counter
from hashlib import sha256

from historical_sources import source_identity as canonical_url
from serendipity_grounding import extract_leads, phrase_in, specific_terms
from source_quality import copied_passages


def plan_intersections(seeds, vectors, limit=4, lead_filter=None):
    """Combine different source-derived clues; never invent a connecting claim."""
    eligible=[s for s in seeds if s.get('report_id')]
    options=[]
    question=lambda s:s.get('original_question',s['question'])
    thread=lambda s:s.get('discovery_query') or question(s)
    phrases={id(s):extract_leads([s],question(s),limit=6) for s in eligible}
    if lead_filter:
        checked=lead_filter([lead for values in phrases.values() for lead in values])
        for seed in eligible:
            phrases[id(seed)]=[lead for lead in checked if seed in lead['seeds']]
    for i,left in enumerate(eligible):
        for right in eligible[i+1:]:
            if (left['report_id']==right['report_id'] or canonical_url(left['url'])==canonical_url(right['url'])
                or specific_terms(thread(left))==specific_terms(thread(right))
                or copied_passages(left['excerpt'],right['excerpt'])): continue
            context=specific_terms(left['excerpt']) & specific_terms(right['excerpt'])
            agreement=float(vectors[left['excerpt']] @ vectors[right['excerpt']])
            if len(context)<2 or agreement<.60: continue
            combinations=[]
            for a in phrases[id(left)]:
                for b in phrases[id(right)]:
                    # Complementary clues, not two copies of the same phrase.
                    if phrase_in(a['phrase'],right['excerpt']) or phrase_in(b['phrase'],left['excerpt']): continue
                    at,bt=specific_terms(a['phrase']),specific_terms(b['phrase'])
                    if not (at-bt and bt-at) or len(at & bt)/max(1,len(at|bt))>=.5: continue
                    # Prefer the mechanism inside a passage over repeating its title.
                    repeated=len(at & specific_terms(question(left)))+len(bt & specific_terms(question(right)))
                    combinations.append((len(at|bt)-2*repeated,a,b))
            if not combinations: continue
            used_left=set();used_right=set()
            for _,a,b in sorted(combinations,key=lambda v:v[0],reverse=True):
                if a['phrase'] in used_left or b['phrase'] in used_right: continue
                query=a['query']+' '+b['query']
                key=sha256(query.casefold().encode()).hexdigest()[:12]
                options.append(dict(id=key,query=query,clues=[a,b],seeds=[left,right],
                                    score=agreement-len(used_left)*.01,shared_context=sorted(context)))
                used_left.add(a['phrase']);used_right.add(b['phrase'])
                if len(used_left)==2: break
    chosen=[];pairs=Counter();queries=set();used=Counter()
    # Cover different questions first; small folders can then try a second,
    # non-repeating combination instead of betting everything on one phrase pair.
    for pair_limit in (1,2):
        for plan in sorted(options,key=lambda p:p['score'],reverse=True):
            reports=tuple(sorted(s['report_id'] for s in plan['seeds']))
            if pairs[reports]>=pair_limit or plan['query'].casefold() in queries or any(used[r]>=3 for r in reports): continue
            chosen.append(plan);pairs[reports]+=1;queries.add(plan['query'].casefold());used.update(reports)
            if len(chosen)>=limit: return chosen
    return chosen


def joint_evidence(plans, matches):
    """A new source must independently pass the existing strong checks for BOTH clues."""
    found=[]
    for plan in plans:
        evidence=[]
        for clue,seed in zip(plan['clues'],plan['seeds']):
            candidates=[m for m in matches if m['tier']=='supported' and m['match_type']=='exact_phrase'
                        and m.get('original_query_similarity',m['direct'])>=.52
                        and m['seed'].get('report_id')==seed['report_id']
                        and canonical_url(m['seed']['url'])==canonical_url(seed['url'])
                        and m['lead']['phrase'].casefold()==clue['phrase'].casefold()]
            if not candidates: break
            best=max(candidates,key=lambda m:m['score'])
            evidence.append(dict(source=best['seed'],phrase=clue['phrase'],excerpt=best['passage'],
                                 score=round(best['score'],3),reason=best['reason']))
        if len(evidence)==2:
            found.append(dict(query=plan['query'],evidence=evidence,score=min(e['score'] for e in evidence),
                note='This newly retrieved source contains evidence relevant to two saved research threads. '
                     'That supports a joint investigation, not a proven causal link, influence, or transferable method.'))
    return max(found,key=lambda item:item['score']) if found else None
