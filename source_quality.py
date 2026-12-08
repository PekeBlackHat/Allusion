"""Explainable discovery filters; never alter saved evidence or decide truth."""
import re
import unicodedata
from collections import Counter

NAV = re.compile(r'back to top|beast index|site map|contact the editor|help using|cookie settings|privacy policy|skip to content|sign in|all rights reserved',re.I)
GAMES = re.compile(r'role[- ]playing game|\brpg\b|\bArM[45]\b|sourcebook supplement|fantasy gaming',re.I)
GAME_INTENT = re.compile(r'\bgames?\b|role[- ]playing|tabletop|popular culture|\bmedia\b|fictional',re.I)
GENERIC_LABEL = set('middle ages medieval bestiary human body research study studies history general sources source bibliography introduction drawing while help index'.split())
GENERIC_LABEL.update('highly original argument comprehensive overview revised edition new volume author publisher published publication university press'.split())

def tokens(text):
    return re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',text).casefold())

def passage_issue(text,question=''):
    if GAMES.search(text) and not GAME_INTENT.search(question):return 'fictional_setting'
    if text.count('|')>=6 and text.count('|')/max(1,len(text.split()))>.035:return 'catalogue_list'
    nav=len(NAV.findall(text))
    sentences=re.findall(r'[^.!?\n]{45,}[.!?](?:\s|$)',text)
    if nav>=3 and len(sentences)<2:return 'navigation_only'
    return ''

def shelfmarks(text):
    """Explicit collection + number, not unqualified dates or folio numbers."""
    text=''.join(c for c in unicodedata.normalize('NFKD',text).casefold() if not unicodedata.combining(c))
    patterns=[r'\b(francais|franc\.?|fr\.|latin|lat\.)\s*(\d{3,7}[a-z]?)\b',
              r'\b(ms\.?\s*[a-z]?)\s*[. ]\s*(\d{2,7}[a-z]?)\b',
              r'\b(ludwig\s+[ivxlc]+)\s+(\d+)\b']
    result={}
    for pattern in patterns:
        for m in re.finditer(pattern,text):
            family=re.sub(r'[.\s]+','',m[1])
            family={'francais':'fr','franc':'fr','latin':'lat'}.get(family,family)
            result.setdefault(family,set()).add(m[2])
    return result

def identifier_conflict(query,text):
    wanted=shelfmarks(query);found=shelfmarks(text)
    return any(family in found and not (values & found[family]) for family,values in wanted.items())

def doc_issue(doc,question=''):
    body='\n'.join(p['text'] for p in doc.text_pages) if doc.text_pages else doc.text
    issue=passage_issue(doc.title+'\n'+body[:2000],question)
    if issue=='catalogue_list' and len(body)>20000:issue=''
    if issue:return issue
    # Discovery queries describe the requested object; broad folder themes do not.
    for query in getattr(doc,'discovery_queries',[])[:1]:
        if identifier_conflict(query,doc.title+' '+body):return 'identifier_conflict'
    return ''

def copied_passages(a,b):
    def shingles(text):
        words=tokens(text)
        return {tuple(words[i:i+5]) for i in range(len(words)-4)}
    x,y=shingles(a),shingles(b)
    return min(len(x),len(y))>=30 and len(x&y)/min(len(x),len(y))>=.72

def phrase_quality(phrase):
    words=tokens(phrase)
    return (2<=len(words)<=7 and '\n' not in phrase and '\ufffd' not in phrase
            and not NAV.search(phrase) and not set(words)<=GENERIC_LABEL
            and not re.search(r'\buniversity press\b|\b(?:ISBN|ISSN)\b',phrase,re.I)
            and words[0] not in {'she','he','they','this','these','those','the','so'}
            and words[-1] not in {'van','von','der','de','del','la','of','and','or','with','in'}
            and not re.fullmatch(r'(?:early |late |mid )?(?:\w+teenth|\w+tieth|\d+(?:th|st|nd|rd)) centur(?:y|ies)',phrase,re.I))

def branch_issue(branch,question=''):
    anchor=branch.get('source_anchor') or {}
    for item in (anchor,branch):
        issue=passage_issue(item.get('excerpt',''),question)
        if issue:return issue
    if copied_passages(anchor.get('excerpt',''),branch.get('excerpt','')):return 'copied_passage'
    return ''

def curate(bridges,question='',documents=()):
    """Keep grounded diversity; audit rejected leads without deleting sources."""
    by_url={d.url:d for d in documents};accepted=[];rejected=[];counts=Counter()
    copy_pairs={}
    for b in bridges:
        scope=question or ' '.join(str(p.get('question') or p.get('report_topic') or '') for p in [b.get('source_anchor') or {}]+b.get('evidence_pair',[]))
        issue=branch_issue(b,scope)
        for u in (b.get('url'),(b.get('source_anchor') or {}).get('url')):
            if not issue and u in by_url:issue=doc_issue(by_url[u],scope)
        pair=tuple(sorted((b.get('url',''),(b.get('source_anchor') or {}).get('url',''))))
        if not issue and all(u in by_url for u in pair):
            if pair not in copy_pairs:
                # Different windows of the same publisher description still do
                # not constitute a connection between independent source texts.
                copy_pairs[pair]=copied_passages(by_url[pair[0]].text,by_url[pair[1]].text)
            if copy_pairs[pair]:issue='copied_passage'
        if issue:
            counts[issue]+=1;rejected.append(dict(id=b['id'],title=b.get('title',''),url=b.get('url',''),reason=issue));continue
        # The same captured target can appear through several routes. Prefer the
        # first ranked branch unless the target passage adds different evidence.
        if any(b.get('url')==p.get('url') and copied_passages(b['excerpt'],p['excerpt']) for p in accepted):
            counts['repeated_target']+=1;rejected.append(dict(id=b['id'],title=b.get('title',''),url=b.get('url',''),reason='repeated_target'));continue
        b['evidence_note']='Two captured passages to compare; historical or scientific agreement remains unverified.'
        accepted.append(b)
    return accepted,dict(version=1,considered=len(bridges),retained=len(accepted),rejected=dict(counts),excluded_leads=rejected)
