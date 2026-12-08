"""Bounded web discovery for maps; search snippets are never passage evidence."""
from source_quality import doc_issue
from hashlib import sha256
from urllib.parse import urlsplit

from allusion import SearchResult
from historical_sources import canonical_url


def document_text(doc):
    pages=getattr(doc,'text_pages',[])
    return '\n\n'.join(p['text'] for p in pages) if pages else doc.text


def document_source(doc):
    return dict(title=doc.title,url=doc.resolved_url or doc.url,text=document_text(doc),
                field='',broad_field='',origin='Retrieved PDF text' if doc.text_pages else 'Retrieved web page',work_id='')


class WebDiscovery:
    MAX_QUERIES=10
    MAX_READS=32

    def __init__(self,agent,search,result,progress,wide=False):
        self.agent=agent;self.searcher=search;self.result=result;self.progress=progress
        self.queries={};self.docs={};self.fingerprints={};self.domains={}
        self.audit=result['audit']
        self.audit.update(web_searches=0,web_candidates=0,web_reads=0,web_readable=0,
                          web_failed_reads=0,reference_reads=0,duplicate_pages=0)
        self.MAX_QUERIES=24 if wide else type(self).MAX_QUERIES
        self.MAX_READS=64 if wide else type(self).MAX_READS
        self.audit.update(web_query_limit=self.MAX_QUERIES,web_read_limit=self.MAX_READS)

    def search(self,query):
        if not callable(self.searcher): return []
        if query in self.queries: return self.queries[query]
        if len(self.queries)>=self.MAX_QUERIES: return []
        self.progress('Searching the public web · '+query[:90])
        self.result['queries'].append(query)
        self.audit['web_searches']+=1
        before=len(getattr(self.agent,'search_warnings',[]))
        try:
            hits=list(self.searcher(query,max_results=6))[:6]
        except Exception:
            hits=[]
            self.warn('A public-web search was unavailable; completed searches and readable sources were retained.')
        if len(getattr(self.agent,'search_warnings',[]))>before:
            self.warn('A public-web search was unavailable; completed searches and readable sources were retained.')
        self.queries[query]=hits
        self.audit['web_candidates']+=len(hits)
        return hits

    def warn(self,message):
        if message not in self.result['warnings']: self.result['warnings'].append(message)

    def read(self,hit,reference=False):
        if not callable(self.searcher): return None
        key=canonical_url(hit.url)
        if not key: return None
        if key in self.docs: return self.docs[key]
        parsed=urlsplit(hit.url)
        if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username or parsed.password: return None
        domain=parsed.hostname.lower().removeprefix('www.')
        if self.audit['web_reads']>=self.MAX_READS or self.domains.get(domain,0)>=4: return None
        self.domains[domain]=self.domains.get(domain,0)+1
        self.audit['web_reads']+=1;self.audit['full_text_reads']+=1
        if reference: self.audit['reference_reads']+=1
        self.progress(('Following a source link · ' if reference else 'Reading web evidence · ')+hit.title[:80])
        self.docs[key]=None
        try: doc=self.agent.fetch_text(hit)
        except Exception: doc=None
        if doc is None or doc.status not in {'ok','thin_text'} or len(document_text(doc))<90:
            self.audit['web_failed_reads']+=1
            return None
        # Redirect aliases and copied pages do not become extra discoveries.
        resolved=canonical_url(doc.resolved_url or doc.url)
        fingerprint=sha256(' '.join(document_text(doc).lower().split()).encode()).hexdigest()
        if (resolved in self.docs and resolved!=key) or fingerprint in self.fingerprints:
            self.audit['duplicate_pages']+=1
            self.docs[key]=self.docs.get(resolved) or self.fingerprints.get(fingerprint)
            return self.docs[key]
        issue=doc_issue(doc,self.result.get('problem',''))
        if issue:
            self.audit.setdefault('source_rejections',{}).setdefault(issue,0)
            self.audit['source_rejections'][issue]+=1
            return None
        self.docs[key]=self.docs[resolved]=doc;self.fingerprints[fingerprint]=doc
        self.audit['web_readable']+=1
        return doc

    def follow(self,doc):
        """One hop through extracted source links, not an unrestricted crawler."""
        if not callable(self.searcher): return
        for link in (doc.original_links+doc.reference_links)[:4]:
            url=link.get('url','')
            if url:
                yield SearchResult(title=link.get('title') or link.get('label') or 'Linked source',url=url)
