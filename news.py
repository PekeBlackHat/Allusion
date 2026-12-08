"""Public news discovery, dated evidence, and conservative coverage grouping.

No generated factual summaries: cards contain attributed source excerpts.
"""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import re
from urllib.parse import urlparse, urljoin
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
from ddgs import DDGS
from pydantic import BaseModel, Field, field_validator, model_validator
from historical_sources import canonical_url
from public_fetch import public_get
from search_intent import SearchIntent, intent_queries, match_intent, intent_note

UTC = timezone.utc
ROLES = {'reporting', 'analysis', 'opinion', 'press_release', 'evidence', 'unclassified'}


def parse_date(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    except ValueError:
        try:
            result = parsedate_to_datetime(value)
        except (ValueError, TypeError, OverflowError):
            return None
    return result.replace(tzinfo=UTC) if result.tzinfo is None else result.astimezone(UTC)


class NewsOptions(BaseModel):
    search_intent: SearchIntent | None = None
    window: str = 'week'
    start: str = ''
    end: str = ''
    region: str = ''
    preferred: list[str] = Field(default_factory=list)
    excluded: list[str] = Field(default_factory=list)
    feeds: list[str] = Field(default_factory=list)

    @field_validator('window')
    @classmethod
    def valid_window(cls, value):
        if value not in {'day', 'week', 'month', 'custom'}:
            raise ValueError('Choose day, week, month, or custom dates.')
        return value

    @field_validator('region')
    @classmethod
    def valid_region(cls, value):
        if len(value) > 100:
            raise ValueError('Keep the location under 100 characters.')
        return value.strip()

    @field_validator('preferred', 'excluded')
    @classmethod
    def domains(cls, values):
        if len(values) > 10:
            raise ValueError('Use at most ten publication domains per list.')
        cleaned = []
        for value in values:
            host = value.strip().lower().removeprefix('www.')
            if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}', host):
                raise ValueError('Enter publication domains, such as example.org, without paths.')
            cleaned.append(host)
        return list(dict.fromkeys(cleaned))

    @field_validator('feeds')
    @classmethod
    def feed_urls(cls, values):
        if len(values) > 3:
            raise ValueError('Use at most three public RSS or Atom feeds.')
        for value in values:
            p = urlparse(value)
            if len(value) > 2000 or p.scheme not in {'http', 'https'} or not p.hostname or p.username or p.password:
                raise ValueError('Feeds must be public HTTP(S) URLs without credentials.')
        return list(dict.fromkeys(values))

    @model_validator(mode='after')
    def date_range(self):
        if self.window == 'custom':
            if not all(re.fullmatch(r'\d{4}-\d{2}-\d{2}', x) for x in (self.start, self.end)):
                raise ValueError('Choose a start and end date.')
            start, end = parse_date(self.start), parse_date(self.end)
            if not start or not end or end < start or (end-start).days > 366:
                raise ValueError('Choose an ordered date range of at most one year.')
            if start.date() > datetime.now(UTC).date():
                raise ValueError('The start date cannot be in the future.')
        return self

    def bounds(self, now):
        if self.window == 'custom':
            return parse_date(self.start), min(parse_date(self.end)+timedelta(days=1), now)
        return now-timedelta(days={'day':1, 'week':7, 'month':30}[self.window]), now


class NewsArticle(BaseModel):
    published: str = ''
    updated: str = ''
    event_date: str = ''
    date_origin: str = ''
    date_status: str = 'unknown'
    role: str = 'unclassified'
    role_evidence: str = ''
    coverage: str = 'snippet_only'
    excerpt: str = ''
    matches: list[str] = Field(default_factory=list)
    uncertainty: list[str] = Field(default_factory=list)
    cluster: str = ''
    copy_of: str = ''
    is_new: bool = False
    relevant: bool = False
    evidence_links: list[dict[str, str]] = Field(default_factory=list)


class NewsStory(BaseModel):
    id: str
    title: str
    lead_url: str
    urls: list[str]
    outlets: int
    copies: int = 0
    is_new: bool = False
    verification: str = 'unverified'
    checks: list[str] = Field(default_factory=list)
    support: list[dict[str, str]] = Field(default_factory=list)


FILLER = set('the a an and or for of to in on from with news latest recent developments articles updates about find show me new what is are has have happened happening some interesting good niche really could would please'.split())


def tokens(value):
    return {w.rstrip('s') if len(w)>4 else w for w in re.findall(r'\w{3,}', value.lower()) if w not in FILLER}


def domain_matches(host, domains):
    return any(host == d or host.endswith('.'+d) for d in domains)


def news_links(html, base):
    links = []
    soup = BeautifulSoup(html, 'html.parser')
    body = soup.find('article') or soup.find('main')
    if not body:
        return links
    for anchor in body.find_all('a', href=True):
        title = anchor.get_text(' ', strip=True)
        url = urljoin(base, anchor['href'])
        if urlparse(url).scheme not in {'https', 'http'}:
            continue
        if re.search(r'\b(study|paper|dataset|filing|transcript|report|ruling|interview)\b', title, re.I) or 'doi.org/' in url:
            if url not in {x['url'] for x in links}:
                links.append({'url':url, 'title':title[:180] or 'Linked evidence'})
        if len(links) >= 60:
            break
    def priority(link):
        url, title=link['url'].lower(),link['title'].lower()
        return (5*('doi.org/' in url or url.endswith('.pdf'))
                +3*bool(re.search(r'\b(study|paper|dataset|filing|ruling|transcript)\b',title))
                +2*any(host in url for host in ('nature.com/','science.org/','journals.','arxiv.org/','pubmed.')))
    return sorted(links,key=priority,reverse=True)[:5]


def feed_items(raw, base):
    if len(raw) > 1024*1024 or re.search(br'<!\s*(DOCTYPE|ENTITY)', raw, re.I):
        raise ValueError('Unsupported or oversized feed.')
    root = ET.fromstring(raw)
    def name(node):
        return node.tag.rsplit('}', 1)[-1]
    items = []
    for item in root.iter():
        if name(item) not in {'item', 'entry'}:
            continue
        fields = {name(n):n for n in item}
        def value(key):
            node = fields.get(key)
            return ''.join(node.itertext()).strip() if node is not None else ''
        link = next((n.attrib.get('href') or (n.text or '') for n in item
                     if name(n)=='link' and n.attrib.get('rel', 'alternate')=='alternate'), '')
        url = urljoin(base, link)
        if urlparse(url).scheme in {'http', 'https'} and link:
            items.append({'title':value('title'), 'url':url,
                          'body':BeautifulSoup(value('description') or value('summary'), 'html.parser').get_text(' ', strip=True)[:1000],
                          'date':value('pubDate') or value('published'), 'date_origin':'feed'})
        if len(items) >= 60:
            break
    return items


def classify(doc, hit, topic, options, now):
    meta = doc.source_metadata
    published = parse_date(meta.get('publication_date'))
    fallback = parse_date(hit.get('date'))
    n = NewsArticle(date_origin='publisher' if published else hit.get('date_origin', 'search') if fallback else '')
    published = published or fallback
    start, end = options.bounds(now)
    if published:
        n.published = published.isoformat()
        n.date_status = 'future' if published > now+timedelta(minutes=5) else 'in_range' if start<=published<=end else 'outside_range'
    for field, key in [('updated', 'modified_date'), ('event_date','event_date')]:
        date = parse_date(meta.get(key))
        if date:
            setattr(n, field, date.isoformat())
    readable = doc.status == 'ok' and len(doc.text) >= 350
    body = doc.text if readable else doc.snippet
    n.coverage = 'article_excerpt' if readable else 'snippet_only'
    query_terms = tokens(topic+' '+options.region)
    title_hits = query_terms & tokens(doc.title)
    n.matches = sorted(query_terms & tokens(doc.title+' '+body))
    n.relevant = bool(query_terms) and len(n.matches)/len(query_terms) >= .65 and bool(title_hits)
    if options.search_intent:
        match = match_intent(options.search_intent, topic, doc.title, body)
        n.matches, n.relevant = match['matches'], match['relevant']
        doc.intent_match = match['relevant']
        doc.relevance_reasons.append(match['reason'])
        query_terms = tokens(options.search_intent.target(topic))
    if not readable:
        n.uncertainty.append('Only search/feed information was available; the article body was not verified.')
    else:
        context = doc.title+' '+meta.get('document_type', '')+' '+doc.text[:600]
        rules = [
            ('press_release', r'\b(press release|news release|for immediate release|business wire|pr newswire)\b'),
            ('opinion', r'\b(opinion|editorial|op-ed|guest column)\b'),
            ('analysis', r'\b(analysis|explainer|what it means)\b'),
            ('evidence', r'\b(dataset|court ruling|full transcript|regulatory filing)\b'),
            ('reporting', r'\b(told (?:us|reporters|[A-Z][\w-]+)|in an interview|our investigation|we (?:interviewed|obtained|visited))\b'),
        ]
        for role, pattern in rules:
            m = re.search(pattern, context, re.I)
            if m:
                n.role, n.role_evidence = role, m.group(0)
                break
        if n.role=='unclassified' and meta.get('schema_type')=='ScholarlyArticle':
            n.role,n.role_evidence='evidence','Publisher identifies the document as a scholarly article.'
        if n.role == 'unclassified':
            n.uncertainty.append('The available text did not establish a reporting genre.')
    sentences = re.split(r'(?<=[.!?])\s+|\n+', body)
    choices = [s.strip() for s in sentences if 35 <= len(s.strip()) <= 650]
    if choices:
        n.excerpt = max(choices, key=lambda s:len(query_terms&tokens(s)))[:320]
    else:
        n.excerpt = body[:320].strip()
    if n.date_origin in {'search','feed'}:
        n.uncertainty.append('Publication date comes from discovery metadata, not the retrieved article.')
    if not n.published:
        n.uncertainty.append('Publication date is unknown; excluded from dated stories.')
    if not n.event_date:
        n.uncertainty.append('Event date was not supplied; publication date is not the event date.')
    n.uncertainty.append('Source labels and story grouping are tentative; coverage is not independent verification.')
    n.evidence_links = getattr(doc, 'news', NewsArticle()).evidence_links
    return n


def group_stories(docs):
    groups = []
    def shingles(text):
        words = re.findall(r'\w+', text.lower())
        return {tuple(words[i:i+7]) for i in range(max(0, len(words)-6))}
    for doc in docs:
        n = doc.news
        if not n.relevant or n.date_status != 'in_range':
            continue
        title = tokens(doc.title)
        group = None
        for members in groups:
            lead = members[0]
            other = tokens(lead.title)
            overlap = len(title&other)/max(1,len(title|other))
            nearby = abs((parse_date(n.published)-parse_date(lead.news.published)).total_seconds()) <= 72*3600
            if nearby and len(title&other)>=3 and overlap>=.55:
                group = members
                break
        if group is None:
            group = []
            groups.append(group)
        for prior in group:
            a,b = shingles(doc.text),shingles(prior.text)
            if doc.status=='ok' and prior.status=='ok' and min(len(a),len(b))>=40 and len(a&b)/min(len(a),len(b))>=.8:
                n.copy_of = prior.url
                break
        group.append(doc)
    stories = []
    for group in groups:
        lead = group[0]
        key = sha256(canonical_url(lead.url).encode()).hexdigest()[:16]
        for doc in group:
            doc.news.cluster = key
        stories.append(NewsStory(id=key,title=lead.title,lead_url=lead.url,urls=[d.url for d in group],
                                 outlets=len({d.domain for d in group}),copies=sum(bool(d.news.copy_of) for d in group),
                                 is_new=any(d.news.is_new for d in group)))
    return stories


def check_story(story, docs, evidence_docs, searched_docs=()):
    """Expose textual corroboration, never infer factual truth from outlet counts."""
    lead = next(d for d in docs if d.url==story.lead_url)
    story.support = []
    story.verification = 'unverified'
    story.checks = ['Publication falls within the selected window ('+lead.news.date_origin+' metadata).']
    if lead.news.coverage != 'article_excerpt':
        story.checks.append('Article text was unavailable; verification cannot proceed.')
        return
    story.checks.append('Article text retrieved. The displayed claim is a source excerpt.')
    if lead.news.role in {'opinion','press_release'}:
        story.checks.append('Opinion and promotional announcements remain outside Evidence checked.')
        return
    claim = tokens(lead.news.excerpt)
    if len(claim)<8:
        story.checks.append('The available excerpt is too short for a meaningful cross-check.')
        return
    linked = {l['url'] for l in lead.news.evidence_links}
    candidates = [(d, 'linked_document') for d in evidence_docs if d.url in linked]
    candidates += [(d,'cross_check_search') for d in searched_docs]
    candidates += [(d,'other_coverage') for d in docs if d.url in story.urls and d.url!=lead.url and not d.news.copy_of]
    for doc, kind in candidates:
        if doc.status!='ok' or doc.domain==lead.domain or doc.news.role in {'opinion','press_release'}:
            continue
        # Near-identical article text is syndication, not an independent check.
        a,b = tokens(lead.text),tokens(doc.text)
        if len(a&b)/max(1,len(a|b))>.8:
            continue
        for sentence in re.split(r'(?<=[.!?])\s+|\n+',doc.text):
            support = tokens(sentence)
            overlap = claim & support
            if not 40<=len(sentence)<=900 or len(overlap)<7 or len(overlap)/len(claim)<.65:
                continue
            if kind!='linked_document' and re.sub(r'\W+','',sentence.lower())==re.sub(r'\W+','',lead.news.excerpt.lower()):
                continue  # Repeated wording alone is not corroboration.
            numbers = set(re.findall(r'\b\d+(?:[.,]\d+)*\b',lead.news.excerpt))
            if numbers and not numbers.issubset(set(re.findall(r'\b\d+(?:[.,]\d+)*\b',sentence))):
                continue
            # A negation mismatch cannot support the quoted claim.
            neg = r'\b(not|never|no|false|denied|untrue)\b'
            if bool(re.search(neg,lead.news.excerpt,re.I))!=bool(re.search(neg,sentence,re.I)):
                continue
            hedge=r'\b(may|might|could|possibly|allegedly)\b'
            if re.search(hedge,sentence,re.I) and not re.search(hedge,lead.news.excerpt,re.I):
                continue
            story.support.append({'url':doc.url,'title':doc.title,'passage':sentence[:900],'kind':kind})
            break
    if story.support:
        story.verification = 'supported'
        story.checks.append('A matching passage was found in a different publisher’s readable text. Inspect both passages; shared sourcing and errors remain possible.')
    else:
        story.checks.append('No corroborating passage was established within the reading budget.')
    story.checks.append('The check covers the displayed excerpt only. It is not a factual guarantee, verification of the whole article, or independent fact-check.')


def explore_news(agent, topic, limit, options, progress=None, previous_urls=()):
    from allusion import AllusionReport, SearchResult
    options = NewsOptions.model_validate(options or {})
    now = datetime.now(UTC)
    agent.research_topic = topic
    agent.news_mode = True
    hits, queries, warnings = [], [], []
    def stage(message, completed=0, total=0):
        if progress:
            progress(message, completed, total)
    query = (topic+' '+options.region).strip()
    search_queries = [query]
    if options.search_intent:
        options.search_intent.focus = options.search_intent.target(topic)
        search_queries = [(q+' '+options.region).strip() for q in intent_queries(options.search_intent, topic)]
        query = search_queries[0]
    search_queries += [query+' site:'+d for d in options.preferred[:2]]
    for q in search_queries:
        stage('Searching the news wires')
        queries.append(q)
        try:
            with DDGS(timeout=15) as ddgs:
                hits.extend(dict(h, date_origin='search') for h in ddgs.news(q, max_results=min(40,limit*2),
                            timelimit={'day':'d','week':'w','month':'m'}.get(options.window)))
        except Exception:
            warnings.append('A news search was unavailable; other completed searches and feeds were retained.')
    for feed in options.feeds:
        stage('Reading specialist feeds')
        queries.append('RSS / Atom: '+feed)
        try:
            response = public_get(feed, timeout=agent.timeout, headers=agent.session.headers, max_bytes=1024*1024)
            hits.extend(feed_items(response.content,response.url))
        except Exception:
            warnings.append('A feed could not be read: '+feed)
    unique = {}
    for h in hits:
        url = h.get('url') or h.get('href') or ''
        host = (urlparse(url).hostname or '').lower()
        if urlparse(url).scheme not in {'http','https'} or domain_matches(host,options.excluded):
            continue
        key = canonical_url(url)
        if key and key not in unique:
            unique[key] = dict(h,url=url)
    terms = tokens(query)
    def rank_hit(h):
        host = urlparse(h['url']).hostname or ''
        if options.search_intent:
            return 10*match_intent(options.search_intent, topic, h.get('title',''), h.get('body',''))['coverage']+domain_matches(host,options.preferred)
        return len(terms&tokens(h.get('title','')))*3+len(terms&tokens(h.get('body','')))+domain_matches(host,options.preferred)
    candidates = sorted(unique.values(),key=rank_hit,reverse=True)
    # Keep multiple outlets in the read budget without preventing specialist coverage.
    counts, diverse, remainder = {}, [], []
    for hit in candidates:
        host = urlparse(hit['url']).hostname
        counts[host] = counts.get(host,0)+1
        (diverse if counts[host]<=3 else remainder).append(hit)
    candidates = (diverse+remainder)[:min(limit+8,48)]
    docs, seen = [], {canonical_url(u) for u in previous_urls}
    for hit in candidates:
        stage('Checking article dates & coverage',len(docs),len(candidates))
        result = SearchResult(title=hit.get('title') or 'Untitled article',url=hit['url'],snippet=hit.get('body',''))
        doc = agent.fetch_text(result)
        if domain_matches(urlparse(doc.resolved_url or doc.url).hostname or '',options.excluded):
            continue
        doc.news = classify(doc,hit,topic,options,now)
        doc.news.is_new = canonical_url(doc.url) not in seen
        doc.discovery_queries = queries
        # Match specificity leads ranking. Preferred outlets get only a small boost.
        score = 75*len(doc.news.matches)/max(1,len(terms))
        if options.search_intent:
            score = 75*match_intent(options.search_intent, topic, doc.title, doc.text or doc.snippet)['coverage']
        score += 10*min(1,len(terms&tokens(doc.title))/max(1,len(terms)))
        score += 5*(doc.news.coverage=='article_excerpt')+5*domain_matches(doc.domain,options.preferred)
        date = parse_date(doc.news.published)
        if date and doc.news.date_status=='in_range':
            score += 5*max(0,1-(now-date).total_seconds()/max(1,(now-options.bounds(now)[0]).total_seconds()))
        doc.ranking_score = round(min(score,100),2)
        doc.relevance_score = round(100*len(doc.news.matches)/max(1,len(terms)),2)
        docs.append(doc)
    docs.sort(key=lambda d:d.ranking_score,reverse=True)
    stories = group_stories(docs)[:limit]
    evidence_docs, visited = [], {canonical_url(d.url) for d in docs}
    for story_index, story in enumerate(stories):
        lead = next(d for d in docs if d.url==story.lead_url)
        for link in lead.news.evidence_links[:1]:
            if len(evidence_docs)>=6 or canonical_url(link['url']) in visited or domain_matches(urlparse(link['url']).hostname or '',options.excluded):
                continue
            stage('Tracing the evidence behind the headlines',len(evidence_docs),6)
            visited.add(canonical_url(link['url']))
            evidence = agent.fetch_text(SearchResult(title=link['title'],url=link['url']))
            evidence.news = classify(evidence,{},topic,options,now)
            evidence.news.date_status = 'supporting_document'
            evidence_docs.append(evidence)
        check_story(story,docs,docs+evidence_docs)
        # Search for corroboration instead of treating links or repeated headlines as proof.
        if story.verification!='supported' and story_index<3 and lead.news.coverage=='article_excerpt' and lead.news.role not in {'opinion','press_release'} and len(evidence_docs)<8:
            stage('Cross-checking a story against other sources',story_index,min(3,len(stories)))
            q=lead.title[:200]
            queries.append('Evidence cross-check: '+q)
            try:
                with DDGS(timeout=15) as ddgs:
                    checks=ddgs.text(q,max_results=4)
            except Exception:
                checks=[]
                warnings.append('A corroboration search was unavailable; its stories remain unchecked.')
            cross_checked=[]
            for hit in checks:
                url=hit.get('href') or hit.get('url') or ''
                host=urlparse(url).hostname or ''
                if not host or canonical_url(url) in visited or host==lead.domain or domain_matches(host,options.excluded):
                    continue
                if len(cross_checked)>=2 or len(evidence_docs)>=8:
                    break
                stage('Reading corroborating material',len(evidence_docs),8)
                visited.add(canonical_url(url))
                evidence=agent.fetch_text(SearchResult(title=hit.get('title') or 'Corroboration candidate',url=url,snippet=hit.get('body','')))
                evidence.news=classify(evidence,{},topic,options,now)
                evidence.news.date_status='supporting_document'
                cross_checked.append(evidence)
                evidence_docs.append(evidence)
            check_story(story,docs,docs+evidence_docs,cross_checked)
    docs.extend(evidence_docs)
    warnings += ['Publication dates are publisher or discovery claims, not independently verified. Unknown and out-of-range dates stay in All candidates.',
                 'Evidence checked means a matching passage was retrieved from a different publisher. It is not independent fact-checking or a guarantee of truth. Inspect the supporting excerpts; shared sourcing is possible.',
                 'News labels describe the available text, not credibility. Grouped outlets may share a source. Scanned, blocked, or paywalled text may be unavailable.']
    if not stories:
        warnings.insert(0,'No relevant dated stories were found in this window. Try a wider range, a more specific subject, or a specialist feed.')
    if options.search_intent:
        warnings += [intent_note(options.search_intent, topic), 'Intent matching uses words and a small vocabulary of related terms, not automatic understanding. Evidence checks are separate from topic relevance.']
    report = AllusionReport(topic=topic,generated_at=now.isoformat(),query=query,sources=docs,themes=[],niche_signals=[],
        mainstream_signals=[],allusions=[],observations=[],analytical_findings=[],cautions=warnings,markdown='',
        mode='news',news_options=options,search_intent=options.search_intent,stories=stories,search_queries=queries,search_candidate_count=len(unique),
        search_audit={'read':len(docs),'stories':len(stories),'requested':limit,'candidates':len(unique)})
    lines = ['# '+topic,'','Allusion Dispatches · '+now.isoformat(),'',f'Date window: {options.bounds(now)[0].isoformat()} to {options.bounds(now)[1].isoformat()}','']
    for story in stories:
        d = next(d for d in docs if d.url==story.lead_url)
        lines += ['## '+d.title,'',d.url,'','Published: '+d.news.published+' ('+d.news.date_origin+')',
                  'Updated: '+(d.news.updated or 'Unknown'),'Event date: '+(d.news.event_date or 'Unknown'),
                  'Tentative label: '+d.news.role+' · '+d.news.coverage,'','Source excerpt: '+d.news.excerpt,'',
                  'Query matches: '+', '.join(d.news.matches),'', 'Coverage: '+', '.join(story.urls),
                  'Evidence check: '+story.verification,'']
        lines += ['- '+c for c in story.checks]+['']
        for support in story.support:
            lines += ['Supporting passage ('+support['url']+'): '+support['passage'],'']
    lines += ['## Research notes','']+['- '+w for w in warnings]+['','## All candidates','']
    lines += [f'- {d.title}: {d.url} — {d.news.date_status}, {d.news.coverage}' for d in docs]
    report.markdown='\n'.join(lines)
    return report
