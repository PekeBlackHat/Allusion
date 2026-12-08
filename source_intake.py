"""User-supplied citations and readable sources; citation lookup is not verification."""
import base64
import binascii
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import re

from pypdf import PdfReader

from allusion import AllusionAgent, AllusionReport, SearchResult, SourceDoc, clean_text
from historical_sources import assess_source, canonical_url
from search_intent import SearchIntent

MAX_FILE = 8 * 1024 * 1024
MAX_TEXT = 300000


def string(data, key, limit, required=False):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value) > limit or '\x00' in value:
        raise ValueError(f'Invalid {key.replace("_", " ")}; use at most {limit:,} characters.')
    value = value.strip()
    if required and not value:
        raise ValueError('Supply ' + key.replace('_', ' ') + '.')
    return value


def validate(data):
    result = {key: string(data, key, limit, key in {'question', 'title'}) for key, limit in
              [('question', 2000), ('title', 500), ('citation', 4000), ('url', 2000),
               ('creator', 500), ('item_date', 100), ('edition', 500), ('locator', 500), ('role_note', 1500)]}
    result['kind'] = data.get('kind')
    result['role'] = data.get('role', 'unsure')
    result['context'] = data.get('context', 'auto')
    if result['kind'] not in ('url', 'text', 'pdf') or result['role'] not in ('unsure', 'primary', 'secondary', 'mixed') or result['context'] not in ('auto', 'history'):
        raise ValueError('Choose a source format, source role, and research context.')
    if result['url'] and not canonical_url(result['url']):
        raise ValueError('Use an HTTP or HTTPS source address.')
    if result['kind'] == 'url' and not result['url']:
        raise ValueError('Choose a source address to retrieve.')
    if result['kind'] == 'text':
        result['text'] = string(data, 'text', MAX_TEXT, True)
        if len(result['text']) < 100:
            raise ValueError('Paste at least 100 characters of actual source text, not just its citation.')
    if result['kind'] == 'pdf':
        encoded = string(data, 'file_base64', (MAX_FILE + 2) // 3 * 4, True)
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError('The PDF upload is not valid. Choose the file again.') from exc
        if len(raw) > MAX_FILE or not raw.lstrip().startswith(b'%PDF-'):
            raise ValueError('Choose a PDF smaller than 8 MB.')
        result['file_bytes'] = raw
    return result


def lookup(citation, agent):
    """Return candidates for the user to inspect, never silently pick an edition."""
    citation = string({'citation': citation}, 'citation', 4000, True)
    if len(citation) < 12:
        raise ValueError('Paste the full citation, including author and title.')
    hits = []
    for url in re.findall(r'https?://[^\s<>"\]]+', citation):
        url = url.rstrip('.,;)')
        if canonical_url(url):
            hits.append({'title': 'Address included in your citation', 'url': url, 'snippet': 'Check the author, title, date, and edition before choosing.'})
    query = re.sub(r'https?://\S+', '', citation).strip()
    if len(query) >= 12:
        for hit in agent.search(query, max_results=6):
            if canonical_url(hit.url):
                hits.append({'title': hit.title, 'url': hit.url, 'snippet': hit.snippet[:700]})
    seen = set()
    candidates = []
    for hit in hits:
        key = canonical_url(hit['url'])
        if key not in seen:
            seen.add(key)
            candidates.append(hit)
    return {'candidates': candidates[:6], 'warnings': list(getattr(agent, 'search_warnings', [])),
            'note': 'Possible matches only. A citation or search result does not verify identity, edition, source role, or readable full text.'}


def pdf_text(raw):
    try:
        reader = PdfReader(BytesIO(raw))
        if reader.is_encrypted and not reader.decrypt(''):
            raise ValueError('This PDF requires a password. Supply an unlocked copy or paste an excerpt.')
        total = len(reader.pages)
        indices = list(range(total)) if total <= 50 else list(range(35)) + list(range(total - 15, total))
        pages = []
        for index in indices:
            text = clean_text(reader.pages[index].extract_text() or '')
            pages.append({'page': index + 1, 'text': text[:6000], 'complete': len(text) <= 6000})
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('Could not read this PDF. Try a text PDF or paste a transcription.') from exc
    text = '\n\n'.join(p['text'] for p in pages)
    if len(text.strip()) < 100:
        raise ValueError('Not enough extractable text. Scanned PDFs need OCR first; you can paste a transcription instead.')
    return text, pages, {'format': 'pdf', 'total_pages': total, 'pages_read': [p['page'] for p in pages],
                         'complete': len(pages) == total and all(p['complete'] for p in pages),
                         'scope': 'Up to 50 pages, 6000 characters per page; first 35 and last 15 for long PDFs. Page numbers refer to the PDF, not printed foliation.'}


def make_report(data, agent):
    if data['kind'] == 'url':
        agent.deep_pdf = True
        agent.deep_source = True
        doc = agent.fetch_text(SearchResult(title=data['title'], url=data['url']))
        if doc.status not in {'ok', 'thin_text'} or len(doc.text.strip()) < 100:
            raise ValueError('Readable text was unavailable at that address. Keep the citation and attach a PDF or paste the source excerpt.')
        if not doc.extraction:
            doc.extraction = {'format': 'html', 'complete': False, 'scope': 'Extracted public-page text, up to 300,000 characters; completeness of the original edition is unverified.'}
    else:
        pages, extraction = [], {'format': 'text', 'complete': False, 'scope': 'User-supplied excerpt; completeness of the original is unknown.'}
        if data['kind'] == 'pdf':
            text, pages, extraction = pdf_text(data['file_bytes'])
            fingerprint = sha256(data['file_bytes']).hexdigest()
        else:
            text = data['text']
            fingerprint = sha256(text.encode('utf-8')).hexdigest()
        # A supplied URL is provenance, not an assertion that this uploaded edition
        # is identical to the public page. Keep the upload identity distinct.
        doc = SourceDoc(title=data['title'], url='urn:allusion:source:' + fingerprint,
                        domain='Your supplied source', text=text[:MAX_TEXT], text_pages=pages, extraction=extraction)
    doc.supplied_source = {k: data[k] for k in ('kind', 'title', 'citation', 'url', 'creator', 'item_date', 'edition', 'locator', 'role', 'role_note')}
    doc.supplied_source['added_at'] = datetime.now(timezone.utc).isoformat()
    doc.source_assessment = assess_source(doc, data['question'], context=data['context'])
    doc.historical_source_type = doc.source_assessment.label
    doc.historical_source_reasons = doc.source_assessment.reasons + doc.source_assessment.uncertainties
    agent.score_source(doc, data['question'])
    caution = 'Your citation, provenance notes, and chosen source role are supplied by you, not independently verified. Automated source assessment stays separate.'
    markdown = '\n\n'.join(['# ' + data['question'], '## ' + doc.title, data['citation'],
        'Your source role: ' + data['role'], 'Automated assessment: ' + doc.historical_source_type,
        *[key.replace('_', ' ').title() + ': ' + data[key] for key in ('creator','item_date','edition','locator','role_note') if data[key]],
        caution, '## Extracted source text', doc.text])
    return AllusionReport(topic=data['question'], query=data['question'], generated_at=datetime.now(timezone.utc).isoformat(),
        sources=[doc], themes=[], niche_signals=[], mainstream_signals=[], allusions=[], observations=[],
        analytical_findings=[], cautions=[caution, 'Mapping sends the research question and extracted search phrases to public search providers; the embedding model runs locally.'],
        markdown=markdown, search_intent=SearchIntent(focus=data['question'], context=data['context']))
