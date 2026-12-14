"""Deterministic BM25, identifier precedence and reciprocal rank fusion.

Scores order reading candidates. They are not calibrated evidence confidence.
"""
from collections import Counter
import math
import re
import unicodedata

STOP = set('a an the and or in on of to for with is are was were by from that this how what does did evidence sources source under otherwise their there these those it its as at be been can could would should not no'.split())


def words(text):
    return [w for w in re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',text).casefold()) if w not in STOP]


def query_terms(text, aliases=()):
    """Only researcher-supplied equivalents; no inferred translations/entities."""
    original=set(words(text));expanded=set(original)
    for group in aliases:
        if any(set(words(term)) and set(words(term)) <= original for term in group):
            expanded.update(words(' '.join(group)))
    return expanded


def alias_queries(question, aliases=(), limit=6):
    """Single explicit substitutions preserve the rest of the original question."""
    if identifiers(question):return []
    result=[]
    for group in aliases:
        found=next((term for term in group if re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',question,re.I)),None)
        if not found:continue
        for term in group:
            if term.casefold()==found.casefold():continue
            query=re.sub(r'(?<!\w)'+re.escape(found)+r'(?!\w)',lambda _:term,question,flags=re.I)
            if query not in result and len(query)<=2000:result.append(query)
            if len(result)>=limit:return result
    return result


def lexical_variant(term):
    """Conservative Latin accent/regular-s fallback, never identifier normalization."""
    folded=''.join(c for c in unicodedata.normalize('NFKD',term) if not unicodedata.combining(c))
    if not folded.isascii() or not folded.isalpha(): return term
    if len(folded)>4 and folded.endswith('s') and not folded.endswith(('ss','us','is','ous')):
        folded=folded[:-1]
    return folded


def identifiers(text):
    patterns = [r'\b10\.\d{4,9}/[^\s<>"\]]+', r'\b(?:PMID|PMC|arXiv|ISBN|RFC)\s*[:#]?\s*[A-Z0-9][A-Z0-9.\-/]{2,}',
                r'\b(?:MS\.?|MSS\.?|Cod\.)\s+(?:(?:[A-Za-z]{2,16}|[IVXLCDM]+)\s+){0,3}[A-Za-z]?[. -]?\d+(?:\.\d+)*\b']
    return {re.sub(r'\s+',' ',m.group().casefold()).rstrip('.,;:)') for pattern in patterns for m in re.finditer(pattern,text,re.I)}


def lexical_rows(records, query, aliases=()):
    wanted=query_terms(query,aliases)
    counts=[Counter(words(r.get('title','')+' '+r.get('excerpt',''))) for r in records]
    lengths=[sum(c.values()) for c in counts]; average=sum(lengths)/max(1,len(lengths))
    # Fallback matches receive less weight than exact surface terms. Keep original
    # words for provenance, and use the same matching rule for document frequency.
    effective=[]
    for c in counts:
        variants=Counter()
        for term,n in c.items(): variants[lexical_variant(term)]+=n
        effective.append({t:c[t] if c[t] else .65*variants[lexical_variant(t)] for t in wanted})
    idf={t:math.log(1+(len(records)-sum(c[t]>0 for c in effective)+.5)/(sum(c[t]>0 for c in effective)+.5)) for t in wanted}
    ids=identifiers(query)
    rows=[]
    for r,c,size in zip(records,effective,lengths):
        score=sum(idf[t]*c[t]*2.2/(c[t]+1.2*(.25+.75*size/max(1,average))) for t in wanted if c[t])
        body=' '.join((r.get('title',''),r.get('url',''),r.get('excerpt','')))
        present=identifiers(body)
        rows.append(dict(record=r,lexical=round(score,6),matched=sorted(t for t in wanted if c[t]),semantic=None,
                         identifier_match=bool(ids and ids <= present)))
    return sorted(rows,key=lambda r:(r['identifier_match'],r['lexical']),reverse=True)


def fuse(rows):
    lexical=sorted((r for r in rows if r['lexical']>0),key=lambda r:r['lexical'],reverse=True)
    semantic=sorted((r for r in rows if r['semantic'] is not None and r['semantic']>=.65),key=lambda r:r['semantic'],reverse=True)
    scores={}
    for ranking in (lexical,semantic):
        for rank,row in enumerate(ranking,1):
            key=row['record']['id'];scores[key]=scores.get(key,0)+1/(60+rank)
    selected=[]
    for row in rows:
        key=row['record']['id']
        if key in scores or row.get('identifier_match'):
            row['retrieval_score']=round(scores.get(key,0),8);selected.append(row)
    return sorted(selected,key=lambda r:(r.get('identifier_match',False),r['retrieval_score']),reverse=True)
