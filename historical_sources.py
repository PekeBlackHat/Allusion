"""Historical discovery, deduplication, and evidence-based source suggestions.

These are explainable heuristics, not provenance verification. Repository names
and file formats never establish whether an item is primary or secondary.
"""
import json
import math
import re
from collections import Counter
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, urljoin

from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

SOURCE_FOCI = {'all', 'primary', 'secondary'}
GUIDE = re.compile(r'\b(?:research guides?|study guides?|teaching guides?|lesson plans?|worksheets?|finding aids?|collection overview|catalog(?:ue)? search|how to find|primary source sets?|teaching resources|annotated bibliography|sources guide|reading list)\b', re.I)
PRIMARY = re.compile(r'\b(?:diar(?:y|ies)|oral histor(?:y|ies)|memoirs?|eyewitness accounts?|letters? (?:from|to|of)|correspondence (?:of|between)|transcription|original document|archival record|census record|(?:speech|treaty|proclamation|petition) (?:of|by|at|to)|manuscripts?|chronicles?|inscriptions?|papyri|papyrus|charters?|illuminated folio)\b', re.I)
ANALYSIS = re.compile(r'\b(?:historiography|historical analysis|literature review|book review|(?:analysis|interpretation|reassessment|reappraisal) of|(?:this article|this essay|this chapter|this paper) (?:argues|examines|analyzes|analyses|explores))\b', re.I)
STOP = set('a an the and or of in on at to for from with by about as is are was were i me my you can could please find finding give show really good best primary secondary source sources research history historical evidence study studies document documents'.split())
STOP.update('what why how did does do explain tell understand during causes effects impact role'.split())


def subject_query(topic):
    """Remove request boilerplate without dropping names, dates, or quotations."""
    text = re.sub(r'^\s*(?:(?:can|could) you\s+)?(?:please\s+)?(?:find|give me|show me|search for|look for)\s+', '', topic, flags=re.I)
    text = re.sub(r'\b(?:primary|secondary)\s+sources?\s*(?:about|on|for)?\s*', '', text, flags=re.I)
    return re.sub(r'\s+', ' ', text).strip() or topic.strip()


def search_plan(topic, focus, default_query, context='auto'):
    if focus not in SOURCE_FOCI:
        raise ValueError('Choose all, primary, or secondary sources.')
    if focus == 'all':
        return [default_query]
    subject = subject_query(topic)
    discipline = 'history' if context == 'history' else query_discipline(topic)
    if discipline != 'history':
        if focus == 'secondary' and discipline == 'general':
            suffixes = ['scholarly analysis', 'critical interpretation', 'research review',
                        'academic article open access', 'analysis filetype:pdf', '']
        elif focus == 'secondary':
            suffixes = ['systematic review', 'literature review synthesis', 'critical analysis',
                        'review open access', 'review filetype:pdf', '']
        elif discipline == 'empirical':
            suffixes = ['original research methods results', 'experimental study data',
                        'observational study measurements', 'dataset methodology', 'research filetype:pdf', '']
        elif discipline == 'literature':
            suffixes = ['original text full text', 'critical edition', 'author manuscript',
                        'digitized edition', 'original text filetype:pdf', '']
        else:
            suffixes = ['primary sources', 'original document full text', 'firsthand account',
                        'original records data', 'original research filetype:pdf', '']
        return [(subject+' '+suffix).strip() for suffix in suffixes]
    if focus == 'primary':
        # Asking why an event happened often retrieves modern explanations.
        # Keep the full question in the first pass, but also seek original items
        # by its subject, without interpretive request words such as "causes".
        core = re.sub(r'\b(?:causes|effects|impact|explain|why|how|did|does|what)\b', '', subject, flags=re.I)
        core = re.sub(r'\s+', ' ', core).strip()
        forms = '(letters OR diaries OR testimony OR proclamation)'
        repository = 'site:sourcebooks.web.fordham.edu OR site:avalon.law.yale.edu OR site:history.hanover.edu'
        if re.search(r'\b(medieval|middle ages|crusad\w*|bestiary|manuscript\w*|byzant\w*|renaissance)\b', subject, re.I):
            forms = '(manuscript OR chronicle) translation'
            repository = 'site:bl.uk OR site:bodleian.ox.ac.uk OR site:themorgan.org'
        elif re.search(r'\b(ancient|antiquity|roman|rome|greek|greece|papyri|egypt\w*|mesopotamia)\b', subject, re.I):
            forms = '(ancient text OR inscription OR papyrus) translation'
            repository = 'site:sourcebooks.web.fordham.edu OR site:perseus.tufts.edu OR site:papyri.info'
        elif re.search(r'\b(united states|american|reconstruction|civil war|slavery|abolition\w*)\b', subject, re.I):
            repository = 'site:loc.gov OR site:archives.gov'
        elif re.search(r'\b(british|britain|england|victorian|tudor)\b', subject, re.I):
            repository = 'site:nationalarchives.gov.uk OR site:bl.uk'
        return [subject+' "primary source"', core+' '+forms,
                core+' (transcript OR translated OR excerpt) original document', core+' ('+repository+')',
                core+' (sourcebook OR archive) full text', subject]
    return [subject+' historical analysis', subject+' historian essay',
            subject+' (site:edu OR site:ac.uk) history article', subject+' open access history journal',
            subject+' historiography filetype:pdf', subject]


def research_query(topic, focus, default_query):
    return search_plan(topic, focus, default_query)[0]


def canonical_url(url):
    """Discard tracking/fragments, retain record IDs and meaningful query values."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in {'http','https'} or not parts.hostname or parts.username or parts.password:
            return None
        host = parts.hostname.lower().removeprefix('www.')
        port = parts.port
        if port and port not in {80,443}:
            host += ':'+str(port)
        query = [(k,v) for k,v in parse_qsl(parts.query, keep_blank_values=True)
                 if not k.lower().startswith('utm_') and k.lower() not in {'fbclid','gclid','msclkid'}]
        return urlunsplit(('https',host,parts.path.rstrip('/') or '/',urlencode(sorted(query)),''))
    except ValueError:
        return None


def source_identity(url):
    """Saved uploads have stable identities, never fabricated public links."""
    if isinstance(url, str) and re.fullmatch(r'urn:allusion:source:[a-f0-9]{64}', url):
        return url
    return canonical_url(url)


def terms(text):
    text = normalize_periods(text)
    aliases={'french':'france','haitian':'haiti','egyptian':'egypt','british':'britain',
             'english':'england','roman':'rome','german':'germany','chinese':'china',
             'indian':'india','industrial':'industry','factory':'industry'}
    words=set()
    for word in re.findall(r'[^\W_]+',text.lower()):
        if word in STOP:
            continue
        word=word[:-3]+'y' if len(word)>5 and word.endswith('ies') else word[:-1] if len(word)>4 and word.endswith('s') and not word.endswith(('ss','is','us')) else word
        words.add(aliases.get(word,word))
    return words


def select_candidates(batches, topic, focus, limit):
    """Fuse independent result lists, then balance topic coverage and host diversity."""
    merged = {}
    for query, results in batches:
        seen_in_pass = set()
        for position, result in enumerate(results):
            url = canonical_url(result.url)
            if not url or url in seen_in_pass:
                continue
            seen_in_pass.add(url)
            entry = merged.setdefault(url, {'result':result.model_copy(deep=True), 'rrf':0, 'queries':[]})
            entry['rrf'] += 1/(60+position+1)
            entry['queries'].append(query)
    topic_terms = terms(subject_query(topic))
    ranked = []
    for url, item in merged.items():
        result = item['result']
        heading = result.title+' '+result.snippet
        coverage = len(topic_terms & terms(heading))/max(1,len(topic_terms))
        signal = bool(PRIMARY.search(heading)) if focus=='primary' else bool(ANALYSIS.search(heading))
        score = coverage*(1+0.10*signal)+item['rrf']*1.5
        if GUIDE.search(result.title):
            score *= .40
        if coverage == 0 and topic_terms:
            score *= .05
        if period_mismatch(topic, result.title):
            score *= .05
        host = urlsplit(url).hostname or ''
        if any(host == d or host.endswith('.'+d) for d in ('wikipedia.org','grokipedia.com','britannica.com')):
            score *= .25  # Reference works remain leads, not requested evidence.
        if focus == 'primary' and re.search(r'\b(testimony|declaration|proclamation|transcript|translated|excerpt|constitution|letter|diary)\b', heading, re.I):
            score *= 1.5
        if focus == 'primary' and re.search(r'\b(summary|overview|causes and consequences|research papers)\b', result.title, re.I):
            score *= .55
        if focus == 'primary' and document_locator(url):
            # Discovery only: an item URL is more promising than an index, but
            # the downloaded content must still earn its own classification.
            score *= 3
        if collection_locator(url):
            score *= .45
        result.discovery_queries = item['queries']
        ranked.append((score,url,result))
    ranked.sort(key=lambda item: (-item[0],item[1]))
    counts, selected, deferred = Counter(), [], []
    cap = max(2, math.ceil(limit*.25))
    for score,url,result in ranked:
        host = urlsplit(url).hostname
        if counts[host]>=cap:
            deferred.append(result)
        else:
            selected.append(result)
            counts[host]+=1
        if len(selected)==limit:
            break
    # A sparse topic should not lose useful candidates merely to enforce diversity.
    return (selected+deferred)[:limit]


def extract_metadata(html):
    soup = BeautifulSoup(html, 'html.parser')
    output = {}
    mapping = {'citation_title':'title','dc.title':'title','dcterms.title':'title',
               'citation_author':'creator','dc.creator':'creator','dcterms.creator':'creator',
               'citation_publication_date':'publication_date','article:published_time':'publication_date',
               'article:modified_time':'modified_date','dc.date':'date_unspecified','dcterms.created':'item_date',
               'dcterms.issued':'publication_date','citation_date':'publication_date',
               'dc.type':'document_type','dcterms.type':'document_type',
               'citation_journal_title':'journal','citation_doi':'doi','dc.identifier':'identifier'}
    for tag in soup.find_all('meta'):
        name = str(tag.get('name') or tag.get('property') or '').lower()
        value = str(tag.get('content') or '').strip()
        if name in mapping and value:
            output.setdefault(mapping[name], value[:500])
    for script in soup.find_all('script',type='application/ld+json')[:10]:
        try:
            data = json.loads(script.string or '')
        except (ValueError,TypeError):
            continue
        nodes = data if isinstance(data,list) else [data]
        for node in nodes[:30]:
            if not isinstance(node,dict):
                continue
            graph = node.get('@graph',[])
            for record in ([node]+graph if isinstance(graph,list) else [node])[:30]:
                if not isinstance(record,dict):
                    continue
                kind = record.get('@type',[])
                kinds = [kind] if isinstance(kind,str) else kind if isinstance(kind,list) else []
                if 'ScholarlyArticle' in kinds:
                    output['schema_type']='ScholarlyArticle'
                if any(k in kinds for k in ('ScholarlyArticle','Article','NewsArticle','BlogPosting')):
                    for field, key in [('headline','title'),('datePublished','publication_date'),('dateModified','modified_date'),('articleSection','document_type')]:
                        value=record.get(field)
                        if isinstance(value,str) and value:
                            output.setdefault(key,value[:500])
                    author=record.get('author')
                    authors=author if isinstance(author,list) else [author]
                    names=[a.get('name','') if isinstance(a,dict) else a if isinstance(a,str) else '' for a in authors[:6]]
                    if any(isinstance(n,str) and n for n in names):
                        output.setdefault('creator','; '.join(n for n in names if isinstance(n,str) and n)[:500])
    heading = soup.find('h1') or soup.find('title')
    if heading:
        output.setdefault('title', heading.get_text(' ', strip=True)[:500])
    sourcebook_titles=[n.get_text(' ',strip=True) for n in soup.select('.H_Title')]
    sourcebook_titles=[t for t in sourcebook_titles if t and not re.match(r'Internet .*Sourcebook',t,re.I)]
    if sourcebook_titles:
        output['document_heading']=' '.join(sourcebook_titles)[:500]
    # Older university sourcebooks often use <font> rather than semantic H1s.
    for node in soup.select('h1,h2,h3,font[size]')[:25]:
        value=node.get_text(' ',strip=True)
        if 12<=len(value)<=220 and re.search(r'\b(?:report|testimony|declaration|letter|diary|constitution|proclamation|speech|petition|treaty|edict)\b',value,re.I) and re.search(r'\b[12][0-9]{3}\b',value) and not node.find('a'):
            output['document_heading']=value
            break
    return output


def classify_historical_source(doc, question=''):
    """Backward-compatible tuple API backed by the question-aware assessment."""
    assessment = assess_source(doc, question)
    return assessment.label, assessment.reasons + assessment.uncertainties


def apply_source_preference(doc, focus):
    if focus=='all' or not doc.relevance_score:
        return
    guide = GUIDE.search(doc.title)
    match = doc.historical_source_type==focus
    multiplier = .55 if guide else 1.12 if match else .92 if doc.historical_source_type=='unclassified' else .72
    doc.ranking_score = round(min(100, (doc.ranking_score or 0)*multiplier),2)
    doc.relevance_reasons.append('Source preference: '+('research guide deprioritized' if guide else 'matching '+focus+' evidence favored' if match else 'classification uncertain; candidate retained' if doc.historical_source_type=='unclassified' else 'opposite source type deprioritized')+'.')


class ClassificationEvidence(BaseModel):
    field: str
    quote: str
    start: int = 0
    end: int = 0


class SourceAssessment(BaseModel):
    question: str = ''
    discipline: str = 'general'
    label: str = 'unclassified'
    confidence: str = 'low'
    material_kind: str = 'unknown'
    reasons: list[str] = Field(default_factory=list)
    evidence: list[ClassificationEvidence] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    evidence_supported: bool = False
    query_match: bool | None = None


def query_discipline(question):
    """Conservative routing hints, not a fixed catalogue of supported subjects."""
    if re.search(r'\b(history|historical|historiography|medieval|ancient|roman|rome|renaissance|victorian|tudor|reconstruction|revolutions?|world war|wwi{1,2}|ww[12]|first world war|second world war|great war|civil war|cold war|empires?|dynast\w*|colonial\w*|imperial\w*|slavery|abolition\w*|suffrage|middle ages|early modern|centur(?:y|ies)|chronicles?|manuscripts?)\b', question, re.I) or re.search(r'\b(?:1[0-9]{3}s?|[1-9][0-9]{0,2}\s*(?:BCE?|CE|AD))\b',question,re.I):
        return 'history'
    if re.search(r'\b(poetry|poems?|novels?|literary|literature criticism|sonnets?|plays?|fiction)\b', question, re.I):
        return 'literature'
    if re.search(r'\b(scien\w*|experiment\w*|clinical|trial|health|biology|chemistry|physics|ferment\w*|flavou?r|microb\w*|ecolog\w*|psycholog\w*|econom\w*|sociolog\w*|algorithm\w*|machine learning|engineer\w*|temperature|migration|education|survey\w*|measure\w*)\b', question, re.I):
        return 'empirical'
    return 'general'


REVIEW = re.compile(r'\b(?:systematic review|scoping review|meta[- ]analysis|literature review|book review|review of (?:the )?(?:evidence|literature|research)|critical (?:analysis|interpretation))\b', re.I)
METHOD = re.compile(r'\b(?:methods?|methodology|participants|sample size|experimental design)\b', re.I)
ORIGINAL = re.compile(r'\b(?:we (?:measured|collected|recruited|surveyed|interviewed|randomi[sz]ed|tested|conducted)|our (?:experiment|study|survey)|participants were (?:recruited|randomi[sz]ed)|data were collected)\b', re.I)
RESULT = re.compile(r'\b(?:results|we found|measurements showed|our findings)\b', re.I)
REPRODUCTION = re.compile(r'(?:^|\n)\s*(?:transcription|translation|original text|full text of (?:the )?(?:letter|speech|treaty|poem))\s*[:\n]', re.I)
CATALOGUE = re.compile(r'\b(?:catalog(?:ue)? (?:record|entry|description)|finding aid|collection overview|item description|scope and content)\b', re.I)


def normalize_periods(text):
    text = re.sub(r'\b(?:world war (?:ii|2|two)|second world war|wwii|ww2)\b', 'wwtwo', text, flags=re.I)
    return re.sub(r'\b(?:world war (?:i|1|one)|first world war|great war|wwi|ww1)\b', 'wwone', text, flags=re.I)


def period_mismatch(question, title):
    wanted = set(re.findall(r'\bww(?:one|two)\b', normalize_periods(question)))
    found = set(re.findall(r'\bww(?:one|two)\b', normalize_periods(title)))
    return bool(wanted and found and not wanted & found)


def query_content_match(question, title, body):
    query=terms(subject_query(question))
    content=terms(title+' '+body)
    # Generic words such as "revolution" must not substitute for Haiti/France.
    anchors=query-{'revolution','empire','ancient','daily','life','working','condition','religious','policy','war'}
    relevant=bool((anchors or query)&content) and not period_mismatch(question,title)
    for period,years in [('wwone',range(1914,1919)),('wwtwo',range(1939,1946))]:
        if period in query and period not in content and not any(str(year) in title+' '+body[:1500] for year in years):
            relevant=False
    return relevant


def overlapping_copy(doc, previous):
    """Recognize overlapping editions without treating title equality as proof."""
    if doc.status not in {'ok','thin_text'} or len(terms(doc.title))<3:
        return ''
    def shingles(text):
        words=re.findall(r'\w+',text.lower())
        return {tuple(words[i:i+7]) for i in range(max(0,len(words)-6))}
    left=shingles(doc.text)
    if len(left)<100:
        return ''
    for other in previous:
        if other.status not in {'ok','thin_text'} or terms(other.title)!=terms(doc.title):
            continue
        right=shingles(other.text)
        if len(right)>=100 and len(left&right)/min(len(left),len(right))>=.7:
            return getattr(other,'duplicate_of','') or other.url
    return ''


def access_barrier(title, text):
    """Do not confuse an HTTP-200 bot/download shell with a readable document."""
    return (len(text) < 2000 and bool(re.search(r'^(?:client challenge|just a moment|access denied|attention required|preparing to download|verify you are human)', title.strip(), re.I))) or (len(text) < 700 and bool(re.search(r'required part of this site could.{0,5}t load|enable javascript and cookies to continue|checking (?:your )?browser',text,re.I)))


def collection_locator(url):
    p=urlsplit(url)
    return bool(re.search(r'/(?:guides?|collections?|subjects|classroom-materials|finding-sources)/|/wiki/(?:Portal|Index|Category):|/(?:asbook|modsbook|sbook|womensbook)\w*\.asp$|/(?:default|index|menu|frenrev)\.asp$',p.path,re.I)) or (p.hostname or '').startswith(('guides.','libguides.'))


def document_locator(url):
    p=urlsplit(url)
    host=p.hostname or ''
    if collection_locator(url):
        return False
    return ((host=='history.hanover.edu' and '/excerpts/' in p.path)
            or (host=='sourcebooks.web.fordham.edu' and p.path.endswith('.asp') and not p.path.endswith('/index.asp'))
            or (host=='avalon.law.yale.edu' and p.path.endswith('.asp') and '/subject_menus/' not in p.path)
            or (host.endswith('wikisource.org') and '/wiki/' in p.path and ':' not in p.path.split('/wiki/',1)[1]))


def assess_source(doc, question, context='auto'):
    """Attach inspectable evidence. Confidence describes a rule, never truth/quality.

    Body evidence must come from retrieved text, never a search snippet. Matching
    a title or hosting domain alone cannot pass the evidence assessment.
    """
    assessment = SourceAssessment(question=question, discipline='history' if context == 'history' else query_discipline(question))
    if doc.status not in {'ok', 'thin_text'}:
        assessment.uncertainties.append('Readable source text was unavailable; scans need OCR before content can be assessed.')
        return assessment
    metadata = doc.source_metadata
    body = doc.text[:9000]
    if len(doc.text) > 9000:
        assessment.uncertainties.append('Source-role assessment uses the opening 9,000 characters. Later sections may serve a different role; assess the passage you cite.')
    # Do not let bibliography/citation lists determine the role of this document.
    body = re.split(r'(?:^|\n)\s*(?:references|bibliography|works cited)\s*:?(?:\n|$)', body, maxsplit=1, flags=re.I)[0]
    title = doc.title
    title_terms = terms(title)
    query_terms = terms(subject_query(question))
    assessment.query_match = query_content_match(question,title,body)
    if access_barrier(title, body):
        assessment.material_kind='access_barrier'
        assessment.uncertainties.append('The retrieved page is an access challenge or download shell, not the source text.')
        return assessment

    def evidence(field, value, match=None):
        start = max(0, match.start()-65) if match else 0
        end = min(len(value), match.end()+155) if match else min(260, len(value))
        assessment.evidence.append(ClassificationEvidence(field=field, quote=value[start:end], start=start, end=end))

    def decide(label, confidence, kind, reason):
        assessment.label, assessment.confidence, assessment.material_kind = label, confidence, kind
        assessment.reasons.append(reason)

    reproduction = REPRODUCTION.search(body)
    argument = re.search(r'\b(?:(?:this article|this essay|this chapter|this paper) (?:argues|examines|analyzes|analyses|explores)|we argue|the author argues|I (?:review|argue|examine|interpret))\b', body, re.I)
    review = REVIEW.search(title)
    review_body = re.search(r'\b(?:we (?:review|synthesi[sz]e)|this (?:review|meta[- ]analysis)|studies were (?:included|reviewed)|we searched (?:databases|the literature))\b', body, re.I)
    original = ORIGINAL.search(body)
    title_analysis = ANALYSIS.search(title) or re.search(r'^(?:a |an |the )?(?:history|biography) of\b', title, re.I)
    # A named review/article can itself be evidence when the question explicitly
    # studies its reception/rhetoric. Never infer this from a generic subject match.
    named_artifact = len(terms(title)) >= 3 and terms(title).issubset(terms(question))
    reception = re.search(r'\b(reception|rhetoric|portrayal|representation|discourse|language used)\b', question, re.I)
    host=(urlsplit(doc.url).hostname or '').lower()
    is_reference = any(host==domain or host.endswith('.'+domain) for domain in ('wikipedia.org','grokipedia.com','britannica.com'))
    history_context = assessment.discipline=='history' or query_discipline(title)=='history' or (assessment.discipline=='general' and query_discipline(body[:1400])=='history')
    first_person = list(re.finditer(r'\b(?:I (?:was|am|have|had|saw|went|worked|write|received|shall)|we (?:were|have|had|saw|declare|shall)|my dear|your (?:majesty|excellency))\b',body,re.I))
    item_identity = re.search(r'\b(?:letter|diary|testimony|declaration|constitution|proclamation|decree|edict|petition|speech|memoir|autobiography|my own story|committee report|treaty|minutes of (?:the )?evidence)\b',title,re.I)
    dated = re.search(r'\b(?:1[0-9]{3}|[1-9][0-9]{0,2}\s*(?:BCE?|CE|AD))\b',title+' '+body[:1500],re.I)
    clauses = list(re.finditer(r'\b(?:article|art\.)\s*[1-9][0-9]?\b|(?:^|\n)\s*[1-9][0-9]?[.)]\s+',body,re.I))
    formal = re.search(r'\b(?:shall|hereby|we declare|be it enacted|do solemnly)\b',body,re.I)
    testimony = re.search(r'\?\s*(?:[—–-]+|A[.:])?\s*(?:I |We |Yes|No[,.; ])', body)
    context_signal = re.search(r'\b(?:historians?|archaeologists?|scholars?|historical (?:context|debate|interpretation)|evidence (?:suggests|shows|for)|contributed to|led to|as a result|because|interpretations?|I review|this (?:chapter|article|essay) (?:discusses|traces|investigates|considers))\b',body,re.I)
    past_narrative = len(re.findall(r'\b(?:was|were|had|became|began|led|resulted|developed|emerged|expanded|introduced|established|believed|lived|worked)\b', body,re.I)) >= 4
    scholarly = bool(metadata.get('journal') and (metadata.get('creator') or metadata.get('doi')))
    catalog_shell = host.endswith('archive.org') and '/details/' in urlsplit(doc.url).path and not reproduction
    if GUIDE.search(title) or collection_locator(doc.url) or re.search(r'\b(?:this (?:annotated )?bibliography|sources on this page|collection of links)\b',body[:500],re.I):
        decide('unclassified', 'low', 'guide', 'A guide points to evidence; it is not itself the original item.')
        evidence('title', title)
    elif (CATALOGUE.search(title+'\n'+body[:700]) or catalog_shell) and not reproduction:
        decide('unclassified', 'low', 'catalogue', 'This describes an item without enough readable original material to classify it as primary.')
        evidence('text', body, CATALOGUE.search(body)) if CATALOGUE.search(body) else evidence('title', title)
    elif named_artifact and reception and len(body) >= 200:
        decide('primary', 'medium', 'artifact', 'The question explicitly studies this named document as evidence of reception or rhetoric. Its claims may still be secondary interpretations.')
        evidence('title', title)
        evidence('text', body)
    elif is_reference and len(body)>=200:
        decide('tertiary', 'medium', 'reference_overview', 'This reference work summarizes existing knowledge. It can lead to sources through its citations, but is kept separate from primary material and interpretive scholarship.')
        evidence('text', body)
    elif reproduction and (argument or title_analysis or review):
        decide('mixed', 'medium', 'edited_original', 'Original text and interpretation appear together. Cite the relevant section separately.')
        evidence('text', body, reproduction)
        evidence('text', body, argument) if argument else evidence('title', title)
    elif (review or review_body) and original and METHOD.search(body) and RESULT.search(body) and re.search(r'\bwe (?:measured|collected|recruited|surveyed|interviewed|randomi[sz]ed|tested)\b', body, re.I):
        decide('mixed', 'medium', 'research_and_review', 'The page combines a review with new data collection. Assess and cite each component separately.')
        evidence('text', body, original)
        evidence('title', title, review) if review else evidence('text', body, review_body)
    elif review or review_body:
        decide('secondary', 'high' if review and review_body else 'medium' if review_body else 'low', 'synthesis', 'The document synthesizes or reviews existing work.')
        if review:
            evidence('title', title, review)
        if review_body:
            evidence('text', body, review_body)
    elif original and METHOD.search(body) and RESULT.search(body):
        decide('primary', 'high', 'original_research', 'The authors describe their own data collection or experiment, methods, and results.')
        for match in (original, METHOD.search(body), RESULT.search(body)):
            evidence('text', body, match)
    elif item_identity and dated and len(body)>=300 and not (argument or title_analysis) and ((len(first_person)>=2 and testimony) or (len(clauses)>=2 and formal) or len(first_person)>=3):
        decide('primary', 'medium', 'historical_document', 'A dated document identity is corroborated by readable testimony, first-person passages, or numbered legal clauses. Modern introductions may surround the original text.')
        evidence('title', title, item_identity)
        if clauses and formal:
            evidence('text',body,clauses[0])
            evidence('text',body,formal)
        else:
            for match in first_person[:2]:
                evidence('text',body,match)
        assessment.uncertainties.append('Verify the attributed creator, original date, edition, and any editorial changes.')
    elif reproduction:
        decide('primary', 'medium', 'reproduction', 'A labeled transcription, translation, or original-text section is present.')
        evidence('text', body, reproduction)
        assessment.uncertainties.append('Check the original creator/date and the editor or translator; a modern publication date is not the original date.')
    elif argument or title_analysis:
        decide('secondary', 'medium' if argument else 'low', 'interpretation', 'The document presents an interpretation or synthesis of other material.')
        if argument:
            evidence('text', body, argument)
        if title_analysis:
            evidence('title', title, title_analysis)
    elif history_context and len(body)>=500 and (past_narrative or len(re.findall(r'\b(?:archaeologists|historians|interpretations|evidence)\b',body,re.I))>=2) and (context_signal or scholarly) and not item_identity and not document_locator(doc.url):
        decide('secondary', 'medium', 'historical_explanation', 'The retrieved text explains past events or interprets historical evidence. This identifies its source role, not its scholarly quality or reliability.')
        evidence('text',body,context_signal)
        if scholarly:
            evidence('metadata.journal',metadata['journal'])
    elif PRIMARY.search(title):
        decide('unclassified', 'low', 'possible_original', 'The title suggests original material, but the available text does not establish its identity.')
        evidence('title', title, PRIMARY.search(title))
    elif metadata.get('document_type'):
        assessment.material_kind = 'metadata_only'
        assessment.reasons.append('Publisher metadata describes a document type; this alone does not establish readable original evidence.')
        evidence('metadata.document_type', metadata['document_type'])
    else:
        assessment.reasons.append('No adequate evidence distinguishes original material from interpretation.')
    if not metadata.get('creator'):
        assessment.uncertainties.append('Creator not supplied in structured metadata.')
    if not metadata.get('item_date'):
        assessment.uncertainties.append('Original creation date not supplied; publication and digitization dates are kept separate.')
    # Relevance must use fetched content/title, not possibly misleading snippets.
    coverage = len(query_terms & terms(title+' '+body)) / max(1, len(query_terms))
    relevant = assessment.query_match
    if not relevant:
        assessment.uncertainties.append('The retrieved content may not address this question or may concern a different historical period.')
    assessment.evidence_supported = (assessment.label in {'primary', 'secondary'}
                                  and assessment.confidence in {'medium', 'high'}
                                  and len(body) >= 200 and relevant
                                  and any(e.field == 'text' for e in assessment.evidence))
    return assessment


def original_links(html, base_url, topic='', limit=2):
    """Return at most two explicit item/full-text links, never crawl navigation.

    Every destination is still fetched through public_get's DNS/redirect checks.
    This only recognizes leads, and does not assign a source type to them.
    """
    soup = BeautifulSoup(html, 'html.parser')
    # Legacy sourcebooks place document content in a table cell. Restrict link
    # discovery to that cell so global sourcebook navigation is never followed.
    content=soup.find(id='tbl_rightnav') or soup
    candidates = []
    for meta in soup.select('meta[name="citation_pdf_url"]')[:2]:
        candidates.append((meta.get('content', ''), 'Full text PDF'))
    for anchor in content.find_all('a', href=True)[:500]:
        if anchor.find_parent(['nav', 'header', 'footer']):
            continue
        if any('nav' in str(p.get('id','')).lower() or 'navigation' in str(p.get('class','')).lower() for p in anchor.parents if p.name in {'div','ul','table'}):
            continue
        label = anchor.get_text(' ', strip=True)[:250]
        if re.search(r'\b(?:full text|view (?:the )?(?:item|document|original)|download (?:pdf|transcript)|transcription|digitized (?:item|manuscript)|original document)\b', label, re.I):
            candidates.append((anchor['href'], label))
        elif collection_locator(base_url) and document_locator(urljoin(base_url,anchor['href'])):
            candidates.append((anchor['href'], label))
        elif PRIMARY.search(label) and terms(topic) & terms(label):
            candidates.append((anchor['href'], label))
    candidates.sort(key=lambda pair: (document_locator(urljoin(base_url,pair[0])),len(terms(topic)&terms(pair[1]))),reverse=True)
    output, seen = [], {canonical_url(base_url)}
    for href, label in candidates:
        url = urljoin(base_url, href)
        key = canonical_url(url)
        if (not key or key in seen or collection_locator(url)
            or re.search(r'\b(login|signin|logout|cart|subscribe)\b|/(?:about/|cv\.|thanks\.|help\.)|[?&](?:action|redlink|veaction)=',url,re.I)):
            continue
        seen.add(key)
        output.append({'url': url, 'title': label})
        if len(output) >= limit:
            break
    return output


def reference_links(html, base_url, topic='', limit=4):
    """Explicit bibliographic links for map discovery, never factual endorsements."""
    soup=BeautifulSoup(html,'html.parser')
    candidates=[]
    for anchor in soup.find_all('a',href=True)[:800]:
        if anchor.find_parent(['nav','header','footer']): continue
        label=anchor.get_text(' ',strip=True)[:250]
        parents=list(anchor.parents)[:5]
        markers=' '.join(str(p.get('id',''))+' '+str(p.get('class','')) for p in parents if p.name)
        cited=bool(re.search(r'\b(?:references?|reflist|bibliography|footnotes?|cite.note)\b',markers,re.I))
        cited=cited or anchor.get('itemprop')=='citation'
        if not cited: continue
        url=urljoin(base_url,anchor['href']);key=canonical_url(url)
        if not key or key==canonical_url(base_url) or urlsplit(url).scheme not in {'http','https'}: continue
        if re.search(r'\b(?:login|signin|logout|subscribe|cart)\b',url,re.I): continue
        context=anchor.parent.get_text(' ',strip=True)[:600]
        candidates.append((len(terms(topic)&terms(context)),url,label or 'Referenced source'))
    candidates.sort(key=lambda item:item[0],reverse=True)
    output=[];seen=set()
    for _,url,label in candidates:
        key=canonical_url(url)
        if key in seen: continue
        seen.add(key);output.append({'url':url,'title':label})
        if len(output)>=limit: break
    return output


def followup_search_plan(topic, focus, docs=(), context='auto'):
    subject = subject_query(topic)
    if focus == 'secondary':
        if context == 'history' or query_discipline(topic)=='history':
            return [subject+' historian interpretation essay',subject+' scholarly history open access -"research guide"']
        return [subject+' review synthesis full text -"research guide"', subject+' interpretation bibliography open access']
    if context == 'history' or query_discipline(topic) == 'history':
        core=re.sub(r'\b(?:causes|effects|impact|explain|why|how|did|does|what)\b','',subject,flags=re.I)
        core=re.sub(r'\s+',' ',core).strip()
        # Pivot to document names actually encountered in relevant source text.
        # No invented titles or topic-specific hand-maintained answer lists.
        leads=[]
        word=r'(?:[A-Z][\w’\'-]+|of|the|and|to|for|on|in|a|an)'
        names=re.compile(r'\b(?:Declaration|Constitution|Petition|Proclamation|Testimony|Letter|Letters|Diary|Memoirs|Chronicle)\s+(?:'+word+r'\s+){1,10}'+word)
        committee=re.compile(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s+(?:Committee|Commission)(?:\s+Report)?\b')
        for doc in docs:
            if doc.status not in {'ok','thin_text'} or doc.source_assessment.query_match is False:
                continue
            for match in list(names.finditer(doc.text))+list(committee.finditer(doc.text)):
                name=re.sub(r'\s+',' ',match.group()).strip()
                name=re.sub(r'\s+(?:of|the|and|to|for|on|in|a|an)$','',name)
                if 12<=len(name)<=100 and name.lower() not in {n.lower() for n in leads}:
                    leads.append(name)
        queries=[core+' "'+name+'" text' for name in leads[:1]]
        return (queries+[core+' primary document text -"research guide"', core+' (letter OR testimony OR proclamation) (site:edu OR site:gov)'])[:2]
    return [subject+' original study methods results full text', subject+' original document data open access']
