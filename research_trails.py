"""Local, extractive research directions and bounded, per-exploration memory.

Questions are invitations to investigate, never generated factual findings.
Every direction is backed by an exact passage from readable source text.
"""
from collections import Counter
import hashlib
import re

from pydantic import BaseModel, Field
from historical_sources import canonical_url


class Evidence(BaseModel):
    source_url: str
    source_title: str
    excerpt: str


class FollowUp(BaseModel):
    id: str
    kind: str
    focus: str
    question: str
    evidence: list[Evidence] = Field(default_factory=list)


class TrailStep(BaseModel):
    report_id: str
    topic: str


class ResearchMemory(BaseModel):
    root_topic: str = ""
    root_report_id: str = ""
    parent_report_id: str = ""
    steps: list[TrailStep] = Field(default_factory=list)
    interests: str = ""
    seen_urls: list[str] = Field(default_factory=list)
    passage: Evidence | None = None
    depth: int = 0
    # Snapshot of a refinement's research context, not a claim verification.
    lineage: dict = Field(default_factory=dict)


# Language glue and publication/navigation boilerplate, not topic categories.
STOP = set('''a an the and or but of in on at to for from with without by as is are
was were be been being it its this that these those i me my we our you your they
their can could would should will do does did have has had how what when where
why which who about into than then also more most very really good great best
better useful interesting find finding show give tell help want need please
research study studies paper papers source sources article articles evidence
information overview review reviews results result conclusion conclusions
abstract introduction discussion copyright reserved rights journal volume issue
published publication author authors download subscribe sign login cookie cookies
privacy policy read full text content page pages figure table supplementary
using used use based such both each other however therefore during between
through across within may might must not no only just up out over under new
reported reports report found observed suggests suggest indicate indicates
shows showed shown examined examines examining analyzed analyses analysis
increased increases increase decreased decreases decrease affected affects
affect influenced influences influence associated related compared compare
including include includes different several many much significant significantly
respectively further well all any some two three one first second third
along against among around before after beyond near since until upon toward
depend depends depended reveal reveals revealed describe describes described
develop develops developed developing explain explains explained explaining
provide provides provided providing contain contains contained involve involves
produce produces produced producing create creates created creating
support supports supported supporting suggest suggesting determine determines
demonstrate demonstrates demonstrated demonstrate represent represents represented
relate relates relating lead leads led allow allows allowed allowing
focus focuses focused focusing consider considers considered considering
affecting influencing changing changed change changes becoming become became
increase increasing decreasing reduce reduced reducing improve improved improving
test tests tested testing investigate investigates investigated exploring explore
'''.split())
WORD = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*", re.UNICODE)
NOISE = re.compile(r'cookie|all rights reserved|sign (?:in|up)|subscribe|privacy policy|javascript|https?://', re.I)


def tokens(text):
    return [m.group().lower() for m in WORD.finditer(text) if m.group().lower() not in STOP and len(m.group()) > 2]


def anchor(topic, limit=9):
    words = list(dict.fromkeys(tokens(topic)))
    return ' '.join(words[:limit]) or topic[:100]


def context_query(topic, memory):
    """Keep the new question central, with a short subject and explicit interests."""
    if not memory or not memory.parent_report_id:
        return topic
    subject = anchor(memory.root_topic)
    query = topic[:600]
    if not set(tokens(subject)).issubset(set(tokens(query))):
        query = subject + ' ' + query
    if len(tokens(topic)) < 5 and memory.steps:
        # Short follow-ups such as "What about temperature?" retain the branch.
        recent = anchor(memory.steps[-1].topic, 7)
        if not set(tokens(recent)).issubset(set(tokens(query))):
            query += ' ' + recent
    if memory.interests:
        query += ' ' + anchor(memory.interests, 6)
    return query


def branch_memory(parent_id, parent, interests=None, passage=None):
    old = parent.research_memory
    seen = list(dict.fromkeys(old.seen_urls + [d.url for d in parent.sources if d.status in {'ok', 'thin_text'}]))
    return ResearchMemory(
        root_topic=old.root_topic or parent.topic,
        root_report_id=old.root_report_id or parent_id,
        parent_report_id=parent_id,
        steps=(old.steps + [TrailStep(report_id=parent_id, topic=parent.topic)])[-12:],
        interests=old.interests if interests is None else interests,
        seen_urls=seen[-200:], passage=passage, depth=old.depth+1,
        lineage=dict(old.lineage),
    )


def validate_passage(parent, value):
    if not isinstance(value, dict) or set(value) != {'source_url', 'excerpt'}:
        raise ValueError('Select a passage from a source in this report.')
    url, excerpt = value['source_url'], value['excerpt']
    if not isinstance(url, str) or not isinstance(excerpt, str) or not 20 <= len(excerpt) <= 600:
        raise ValueError('Select between 20 and 600 characters from one source.')
    for doc in parent.sources:
        if doc.url == url and doc.status in {'ok', 'thin_text'} and excerpt in doc.text:
            return Evidence(source_url=url, source_title=doc.title, excerpt=excerpt)
    raise ValueError('That passage could not be matched to readable text in this report.')


def passage_question(passage):
    return 'Investigate this passage: “' + passage.excerpt + '”'


def generate_follow_ups(topic, docs, memory=None):
    """Rank source phrases by repetition, relevance and novelty; diversify leads.

    This works across subjects without hardcoded flavors, periods, or categories.
    Sparse/failed results yield fewer directions rather than invented evidence.
    """
    subject = (memory.root_topic if memory and memory.root_topic else topic)
    topic_words = set(tokens(subject))
    interest_words = set(tokens(memory.interests)) if memory else set()
    explored = set(tokens(topic + ' ' + ' '.join(step.topic for step in memory.steps))) if memory and memory.parent_report_id else set()
    records = {}
    for doc in sorted(docs, key=lambda d: d.ranking_score or 0, reverse=True):
        if doc.status not in {'ok', 'thin_text'} or doc.relevance_score <= 0 or not canonical_url(doc.url):
            continue
        # Limit work even on long PDFs. Keep exact substrings for citations.
        sentences = re.split(r'(?<=[.!?])\s+|\n+', doc.text[:24000])
        for sentence in sentences[:160]:
            sentence = sentence.strip()
            if not 55 <= len(sentence) <= 500 or NOISE.search(sentence):
                continue
            st = set(tokens(sentence))
            relevance = len(st & (topic_words | set(tokens(topic))))
            if not relevance:
                continue
            matches = list(WORD.finditer(sentence))
            chunks, chunk = [], []
            for word in matches:
                gap = sentence[chunk[-1].end():word.start()] if chunk else ''
                if word.group().lower() in STOP or len(word.group()) < 3 or (chunk and re.search(r'[^\s-]', gap)):
                    if chunk:
                        chunks.append(chunk)
                    chunk = []
                if word.group().lower() not in STOP and len(word.group()) >= 3:
                    chunk.append(word)
            if chunk:
                chunks.append(chunk)
            for chunk in chunks:
                # Long clauses are poor focus phrases: avoid arbitrary fragments.
                if len(chunk) > 4:
                    continue
                phrase = sentence[chunk[0].start():chunk[-1].end()]
                words = set(tokens(phrase))
                if not words - topic_words or not 4 <= len(phrase) <= 65:
                    continue
                if words <= explored:
                    continue
                key = phrase.lower()
                entry = records.setdefault(key, {'phrase': phrase, 'hits': 0, 'score': 0, 'evidence': {}})
                entry['hits'] += 1
                score = min(3, relevance) + min(3, len(words)) + 2*len(words & interest_words)
                score += min(1, (doc.ranking_score or 0)/100)
                entry['score'] = max(entry['score'], score)
                entry['evidence'].setdefault(canonical_url(doc.url), Evidence(source_url=doc.url, source_title=doc.title, excerpt=sentence))
    ranked = sorted(records.values(), key=lambda e: (e['score']+min(2,e['hits']*.3)+min(2,len(e['evidence'])-1),len(e['phrase'])), reverse=True)
    selected, used_words, used_urls = [], set(), Counter()
    context = anchor(subject, 8)
    for entry in ranked:
        phrase = entry['phrase']
        words = set(tokens(phrase))
        if words & used_words:
            continue
        evidence = sorted(entry['evidence'].values(), key=lambda e: used_urls[e.source_url])[:2]
        # Prefer different source perspectives where the available text permits.
        if selected and all(used_urls[e.source_url] for e in evidence) and any(not used_urls[e.source_url] for r in ranked for e in r['evidence'].values()):
            continue
        if len(evidence) > 1:
            kind = 'Compare perspectives'
            question = f'How do these sources explain “{phrase}” in {context}, and where do their accounts differ?'
        elif not selected:
            kind = 'Look closer'
            question = f'What can we learn about “{phrase}” in the context of {context}?'
        else:
            kind = 'Follow the evidence'
            question = f'What further evidence helps explain “{phrase}” in {context}?'
        identifier = hashlib.sha256((question+evidence[0].source_url).encode()).hexdigest()[:16]
        selected.append(FollowUp(id=identifier, kind=kind, focus=phrase, question=question, evidence=evidence))
        used_words |= words
        used_urls.update(e.source_url for e in evidence)
        if len(selected) == 3:
            break
    return selected


def trail_markdown(memory, follow_ups):
    lines = ['\n\n## Keep exploring\n']
    if memory.parent_report_id:
        lines += ['Original question: '+memory.root_topic, '\nResearch trail:']
        lines += ['- '+step.topic for step in memory.steps]
    if memory.interests:
        lines += ['\nInterests for this exploration: '+memory.interests]
    if memory.passage:
        lines += ['\nSelected passage:', '> '+memory.passage.excerpt.replace('\n', '\n> '), memory.passage.source_url]
    for lead in follow_ups:
        lines += ['\n### '+lead.question]
        for evidence in lead.evidence:
            lines += ['> '+evidence.excerpt.replace('\n', '\n> '), evidence.source_title+' — '+evidence.source_url]
    if not follow_ups:
        lines += ['Not enough relevant readable text to suggest a source-backed direction.']
    lines += ['\nThese questions come from extracted source passages; they are research leads, not verified findings.']
    return '\n\n'.join(lines)
