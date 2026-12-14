"""Project claim notebooks: exact captured evidence, explicit review, no generated facts."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import html
import json
import math
import re
import unicodedata
import uuid

from passage_index import PassageIndex
from research_folders import FolderStore

RELATIONS = {'association', 'analogy', 'influence', 'causation', 'description', 'comparison'}
STANCES = {'supports', 'challenges', 'context'}
WITNESSES = {'exact', 'parallel', 'secondary', 'unknown'}
CLASSES = {'unclassified', 'direct_documentation', 'shared_tradition', 'contextual_comparison', 'hypothesis'}
MECHANISM_FIELDS = ('agent', 'recipient', 'medium', 'boundary', 'before', 'after', 'intervention')
DIRECTIONS = ('evidence', 'challenge', 'alternative', 'precedent', 'chronology')


def invalidate_review(claim):
    """Preserve the researcher's reasoning when its basis changes."""
    if claim.get('review'):
        claim['review']['stale'] = True


def now():
    return datetime.now(timezone.utc).isoformat()


def string(value, limit, label, required=False):
    if not isinstance(value, str) or len(value) > limit or '\x00' in value:
        raise ValueError(f'{label} must be text of at most {limit} characters.')
    value = value.strip()
    if required and not value:
        raise ValueError(f'Enter {label.lower()}.')
    return value


def choice(value, choices, label):
    if not isinstance(value, str) or value not in choices:
        raise ValueError(f'Choose a valid {label}.')
    return value


def tokens(value):
    # Unicode words preserve user-provided multilingual variants; no invented translation.
    return set(re.findall(r'[^\W_]+', unicodedata.normalize('NFKC', value).casefold()))


def profile(data):
    aliases = data.get('aliases', [])
    if not isinstance(aliases, list) or len(aliases) > 20:
        raise ValueError('Use up to 20 vocabulary groups.')
    clean = []
    for group in aliases:
        if not isinstance(group, list) or not 2 <= len(group) <= 6:
            raise ValueError('Each vocabulary group needs 2–6 terms or spelling variants.')
        clean.append([string(x, 100, 'Vocabulary term', True) for x in group])
    return dict(question=string(data.get('question', ''), 2000, 'Research question'),
                context=string(data.get('context', ''), 1000, 'Scope and constraints'), aliases=clean)


def claim_fields(data):
    mechanism = data.get('mechanism', {})
    if not isinstance(mechanism, dict):
        raise ValueError('Mechanism must contain named fields.')
    chronology = data.get('chronology', {})
    if not isinstance(chronology, dict):
        raise ValueError('Chronology must contain year ranges.')
    years = {}
    for key in ('cause_start', 'cause_end', 'effect_start', 'effect_end'):
        value = chronology.get(key)
        if value in (None, ''):
            years[key] = None
        elif type(value) is int and -10000 <= value <= 10000:
            years[key] = value
        else:
            raise ValueError('Use integer years between -10000 and 10000; negative years mean BCE.')
    for side in ('cause', 'effect'):
        a, b = years[side+'_start'], years[side+'_end']
        if (a is None) != (b is None) or (a is not None and a > b):
            raise ValueError('Provide both ends of each date range, in order.')
    return dict(text=string(data.get('text', ''), 2000, 'Claim', True),
                relation=choice(data.get('relation', 'association'), RELATIONS, 'relationship'),
                mechanism={k:string(mechanism.get(k, ''), 240, k) for k in MECHANISM_FIELDS},
                chronology=years)


def find_claim(state, claim_id):
    claim = next((c for c in state['claims'] if c['id'] == claim_id), None)
    if claim is None:
        raise ValueError('Choose an existing claim.')
    return claim


def search_plan(claim, settings):
    base = claim['text']
    scope = settings.get('context', '')
    context = f' {scope}' if scope else ''
    suffixes = dict(evidence='sources evidence', challenge='counterexamples criticism conflicting evidence',
                    alternative='alternative explanations competing interpretations',
                    precedent='prior research literature review', chronology='earlier examples chronology dates')
    plan = [dict(direction=k, query=(base+context+' '+v)[:4000]) for k,v in suffixes.items()]
    for group in settings.get('aliases', []):
        found = next((term for term in group if re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)', base, re.I)), None)
        if found:
            for term in group:
                if term.casefold() != found.casefold():
                    translated = re.sub(r'(?<!\w)'+re.escape(found)+r'(?!\w)', lambda m:term, base, flags=re.I)
                    plan.append(dict(direction='vocabulary', query=(translated+context)[:4000]))
    return plan[:12]


def source_catalog(contexts):
    index = PassageIndex(contexts)
    records = [PassageIndex.public(r) for r in index.records]
    keys = {r['id']:r['key'] for r in index.records}
    for r in records:
        doc = index.docs[keys[r['id']]]['doc']
        r['capture'] = dict(status=doc.status, scope=doc.extraction.get('scope', 'Saved excerpt only.'),
                            complete=bool(doc.extraction.get('complete')),
                            fingerprint=sha256(r['excerpt'].encode()).hexdigest())
    return index, records


def retrieve(contexts, query, settings, semantic=False, encoder=None):
    index, records = source_catalog(contexts)
    from research_retrieval import lexical_rows, fuse
    scored = lexical_rows(records,query,settings.get('aliases', []))
    compared = 0
    if semantic and records:
        if encoder is None:
            from semantic_local import embed
            encoder = embed
        # Balanced semantic sampling includes sources without lexical overlap.
        sample, seen = [], set()
        buckets = {}
        for row in scored:
            buckets.setdefault(row['record']['url'], []).append(row)
        while len(sample) < 512 and any(buckets.values()):
            for bucket in buckets.values():
                if bucket and len(sample) < 512:
                    item = bucket.pop(0); sample.append(item); seen.add(item['record']['id'])
        vectors = encoder([query]+[x['record']['excerpt'] for x in sample])
        for i,row in enumerate(sample):
            row['semantic'] = round(float(vectors[0] @ vectors[i+1]), 4)
        compared = len(sample)
    # These scores order reading candidates, never decide support/contradiction.
    scored = fuse(scored)
    selected, per_source = [], {}
    for row in scored:
        key = row['record']['url']
        if per_source.get(key, 0) >= 4:
            continue
        selected.append(row); per_source[key] = per_source.get(key, 0)+1
        if len(selected) == 24:
            break
    return dict(candidates=selected, coverage=index.coverage, indexed=len(records), semantic_compared=compared,
                note='Reading candidates, not classified evidence. Review the passage before attaching it.')


def warnings(claim):
    messages = []
    years = claim.get('chronology', {})
    a, b = years.get('cause_start'), years.get('effect_end')
    if a is not None and b is not None and a > b:
        messages.append('The proposed cause begins after the entire effect range. Reconsider the direction or dates.')
    if claim['relation'] in {'causation', 'influence'}:
        direct = any(e['stance']=='supports' and e['witness']=='exact' and e['evidence_class']=='direct_documentation'
                     and e['record']['provenance']['material_kind'] not in {'catalogue_description','bibliography'}
                     and e.get('availability')=='current' for e in claim['evidence'])
        if not direct:
            messages.append('Influence or causation needs direct supporting evidence from the exact object, edition, study, or event. Similarity and parallel witnesses are insufficient.')
    if any(e.get('availability')!='current' for e in claim['evidence']):
        messages.append('Some evidence is no longer in the current project capture. Its saved quotation is retained for audit.')
    if not any(e['stance']=='challenges' for e in claim['evidence']):
        messages.append('No challenging evidence is attached. This is an open gap, not confirmation.')
    if not any(s['direction']=='challenge' and s.get('available') for s in claim['searches']):
        messages.append('No completed counterevidence search remains in this project.')
    return messages


def decorate(state, contexts):
    state = deepcopy(state)
    _, records = source_catalog(contexts)
    current = {r['id']:r for r in records}
    ids = {c['id'] for c in contexts}
    for claim in state['claims']:
        for e in claim['evidence']:
            r = current.get(e['record']['id'])
            e['availability'] = 'current' if r and r['excerpt']==e['record']['excerpt'] else 'not_in_current_capture'
        for s in claim['searches']:
            s['available'] = s['report_id'] in ids
        claim['warnings'] = warnings(claim)
        claim['search_plan'] = search_plan(claim, state['profile'])
        if claim.get('review') and any(e['availability']!='current' for e in claim['evidence']):
            claim['review']['stale'] = True
    state['limits'] = 'Quotes are checked against saved text, not independently verified against the original. Mechanisms, witness types, evidence classes, and verdicts are researcher assessments. No OCR or visual analysis is performed.'
    state['mechanism_comparisons'] = []
    claims = [c for c in state['claims'] if not c.get('archived')]
    for i, left in enumerate(claims):
        for right in claims[i+1:]:
            shared = []
            for field in MECHANISM_FIELDS:
                a, b = tokens(left['mechanism'][field]), tokens(right['mechanism'][field])
                if a and b and len(a & b)/len(a | b) >= .6:
                    shared.append(field)
            if len(shared) >= 2:
                state['mechanism_comparisons'].append(dict(left=left['id'],right=right['id'],shared_fields=shared,
                    classification='researcher_model_comparison',note='Shared fields in your analytical models. This does not establish a shared cause, equivalent mechanism, or historical transmission.'))
    state['mechanism_comparisons'] = state['mechanism_comparisons'][:50]
    return state


class InvestigationStore(FolderStore):
    def __init__(self, path):
        super().__init__(path)
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS investigations(
                folder_id TEXT PRIMARY KEY REFERENCES folders(id) ON DELETE CASCADE,
                revision INTEGER NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS investigation_versions(
                folder_id TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                revision INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(folder_id,revision));''')

    def _state(self, db, owner, folder_id):
        self._folder(db, owner, folder_id)
        row = db.execute('SELECT data FROM investigations WHERE folder_id=?', (folder_id,)).fetchone()
        return json.loads(row[0]) if row else dict(version=1, revision=0, profile=profile({}), claims=[])

    def get_state(self, owner, folder_id):
        with self.connect() as db:
            return self._state(db, owner, folder_id)

    def versions(self, owner, folder_id):
        with self.connect() as db:
            self._folder(db,owner,folder_id)
            return [dict(revision=row['revision'], **{k:json.loads(row['data']).get(k) for k in ('updated','claims','profile')})
                    for row in db.execute('SELECT revision,data FROM investigation_versions WHERE folder_id=? ORDER BY revision',(folder_id,))]

    def _save(self, db, folder_id, state):
        state['revision'] += 1; state['updated'] = now()
        raw = json.dumps(state, ensure_ascii=False)
        db.execute('INSERT OR REPLACE INTO investigations VALUES(?,?,?)', (folder_id,state['revision'],raw))
        db.execute('INSERT INTO investigation_versions VALUES(?,?,?)', (folder_id,state['revision'],raw))

    def mutate(self, owner, folder_id, expected, action, data, contexts):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            state = self._state(db, owner, folder_id)
            if type(expected) is not int or expected != state['revision']:
                raise RuntimeError('This investigation changed in another window. Reload it before saving.')
            if action == 'profile':
                state['profile'] = profile(data)
                for c in state['claims']: invalidate_review(c)
                db.execute('UPDATE folders SET revision=revision+1 WHERE id=?',(folder_id,))
            elif action == 'explanations':
                observation = string(data.get('observation'), 2000, 'Observation', True)
                ids = data.get('claims')
                if (not isinstance(ids, list) or not 2 <= len(ids) <= 5 or
                        not all(isinstance(i, str) for i in ids) or len(set(ids)) != len(ids)):
                    raise ValueError('Choose two to five different claims.')
                group = [find_claim(state, i) for i in ids]
                if any(v['archived'] for v in group) or len({v['text'] for v in group}) != len(ids):
                    raise ValueError('Choose distinct active explanations.')
                state.setdefault('explanations', []).append(dict(id=uuid.uuid4().hex,
                    observation=observation, claims=ids, wording=[v['text'] for v in group],
                    at=now(), version=expected+1))
            elif action == 'add_claim':
                if len(state['claims']) >= 100:
                    raise ValueError('Use up to 100 claims per project.')
                state['claims'].append(dict(id=uuid.uuid4().hex, **claim_fields(data), created=now(),
                                           evidence=[], searches=[], review=None, archived=False))
            else:
                c = find_claim(state, data.get('claim_id'))
                if action == 'edit_claim':
                    c.update(claim_fields(data)); invalidate_review(c)
                elif action == 'revise_claim':
                    text = string(data.get('text'), 2000, 'Revised claim', True)
                    reason = string(data.get('reason'), 2000, 'Reason for revision', True)
                    if c['archived'] or text == c['text']:
                        raise ValueError('Change the wording of an active claim first.')
                    selected = data.get('evidence_ids', [])
                    if not isinstance(selected, list) or not all(isinstance(i, str) for i in selected):
                        raise ValueError('Choose attached evidence.')
                    linked = [e for e in c['evidence'] if e['id'] in selected]
                    if len(linked) != len(selected):
                        raise ValueError('Check the selected evidence.')
                    c.setdefault('revisions', []).append(dict(previous=c['text'], revised=text,
                        reason=reason, at=now(), from_version=expected, to_version=expected+1,
                        evidence=[dict(id=e['id'], stance=e['stance'], record=deepcopy(e['record']),
                                       locator_note=e.get('locator_note','')) for e in linked]))
                    c['text'] = text
                    invalidate_review(c)
                elif action == 'archive':
                    if type(data.get('archived')) is not bool:
                        raise ValueError('Choose whether to archive the claim.')
                    c['archived'] = data['archived']
                elif action == 'attach':
                    _, records = source_catalog(contexts)
                    r = next((r for r in records if r['id']==data.get('passage_id')), None)
                    if r is None:
                        raise ValueError('The passage is no longer available. Find evidence again.')
                    if len(c['evidence']) >= 60:
                        raise ValueError('Use up to 60 passages per claim.')
                    if any(e['record']['id']==r['id'] for e in c['evidence']):
                        raise ValueError('This passage is already attached. Edit its assessment instead.')
                    c['evidence'].append(dict(id=uuid.uuid4().hex, record=r, attached=now(), **self._assessment(data)))
                    invalidate_review(c)
                elif action == 'assess_evidence':
                    e = next((e for e in c['evidence'] if e['id']==data.get('evidence_id')), None)
                    if e is None: raise ValueError('Choose attached evidence.')
                    e.update(self._assessment(data)); invalidate_review(c)
                elif action == 'reasoning_note':
                    # An annotation belongs to this exact attachment. It never
                    # edits the capture, the assessment or the review.
                    e = next((e for e in c['evidence'] if e['id']==data.get('evidence_id')), None)
                    if e is None:
                        raise ValueError('Choose attached evidence.')
                    fields = {key: string(data.get(key, ''), 2000, key)
                              for key in ('rationale', 'assumptions', 'limitations', 'questions')}
                    if not any(fields.values()):
                        raise ValueError('Write a note before saving.')
                    e['reasoning'] = dict(**fields, claim_text=c['text'], at=now(), by='researcher')
                elif action == 'review':
                    verdict = choice(data.get('verdict'), {'supported','mixed','challenged','insufficient'}, 'verdict')
                    note = string(data.get('note',''), 2000, 'Review rationale', True)
                    live = find_claim(decorate(state, contexts), c['id'])
                    if verdict in {'supported','mixed','challenged'} and not live['evidence']:
                        raise ValueError('Attach traceable evidence before assessing this claim.')
                    if verdict == 'supported':
                        if not any(e['stance']=='supports' and e['availability']=='current' for e in live['evidence']):
                            raise ValueError('A supported assessment needs current supporting evidence.')
                        if any(e['availability']!='current' for e in live['evidence']):
                            raise ValueError('Resolve unavailable evidence before marking this claim supported.')
                        if c['relation'] in {'causation','influence'} and any('proposed cause' in w or 'needs direct' in w for w in live['warnings']):
                            raise ValueError('The causal/influence claim lacks direct evidence or conflicts with its date ranges.')
                    if verdict=='challenged' and not any(e['stance']=='challenges' for e in live['evidence']):
                        raise ValueError('Attach challenging evidence for a challenged assessment.')
                    if verdict=='mixed' and not {'supports','challenges'} <= {e['stance'] for e in live['evidence']}:
                        raise ValueError('A mixed assessment needs supporting and challenging passages.')
                    c['review'] = dict(verdict=verdict, note=note, at=now(), by='researcher', stale=False)
                else:
                    raise ValueError('Choose an investigation action.')
            self._save(db, folder_id, state)
            return state

    @staticmethod
    def _assessment(data):
        return dict(stance=choice(data.get('stance','context'), STANCES, 'evidence role'),
                    witness=choice(data.get('witness','unknown'), WITNESSES, 'witness relationship'),
                    evidence_class=choice(data.get('evidence_class','unclassified'), CLASSES, 'evidence class'),
                    note=string(data.get('note',''), 2000, 'Evidence note'),
                    locator_note=string(data.get('locator_note',''), 240, 'Original locator'))

    def record_search(self, owner, folder_id, claim_id, direction, query, report_id):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE'); state=self._state(db,owner,folder_id)
            c=find_claim(state,claim_id)
            c['searches'].append(dict(direction=direction,query=query,report_id=report_id,at=now()))
            c['searches']=c['searches'][-100:]; invalidate_review(c)
            self._save(db,folder_id,state)


def dossier(state, name):
    """Standalone, script-free dossier. All user/source text is escaped."""
    esc = lambda x:html.escape(str(x), quote=True)
    body = [f'<h1>{esc(name)}</h1><p>Allusion · Evidence dossier · revision {state["revision"]}</p>',
            f'<p>{esc(state["profile"]["question"])}</p><p>{esc(state["profile"]["context"])}</p>',
            f'<aside>{esc(state["limits"])}</aside>']
    bibliography = {}
    for c in state['claims']:
        if c.get('archived'): continue
        review = c.get('review')
        body += [f'<article><h2>{esc(c["text"])}</h2><p>{esc(c["relation"])} · '+
                 (f'Researcher assessment: {esc(review["verdict"])}'+(' (needs re-review)' if review.get('stale') else '') if review else 'Unreviewed hypothesis')+'</p>']
        if review: body.append(f'<p>{esc(review["note"])}</p>')
        for w in c['warnings']: body.append(f'<aside>{esc(w)}</aside>')
        fields = [(k,v) for k,v in c['mechanism'].items() if v]
        if fields: body.append('<h3>Researcher mechanism model</h3><dl>'+''.join(f'<dt>{esc(k)}</dt><dd>{esc(v)}</dd>' for k,v in fields)+'</dl>')
        if any(v is not None for v in c['chronology'].values()): body.append('<p>Researcher date ranges: '+esc(json.dumps(c['chronology']))+'</p>')
        for e in c['evidence']:
            r=e['record']; p=r['provenance']; url=r['url']; safe=url.startswith(('https://','http://'))
            source=f'<a href="{esc(url)}">{esc(r["title"])}</a>' if safe else esc(r['title'])
            bibliography[url]=dict(title=r['title'],citation=p.get('citation',''),url=url)
            body.append(f'<section><h3>{esc(e["stance"])} · {source}</h3><blockquote>{esc(r["excerpt"])}</blockquote><p>{esc(p["locator"])} · {esc(p["material_kind"])} · {esc(e["availability"])}</p><p>Witness: {esc(e["witness"])} · Evidence class: {esc(e["evidence_class"])}</p><p>{esc(e["note"])}</p><p>Researcher locator: {esc(e["locator_note"])}</p><small>Capture: {esc(r["capture"]["scope"])} · SHA-256 {esc(r["capture"]["fingerprint"])}</small></section>')
        body.append('<h3>Completed discovery searches</h3><ul>'+''.join(f'<li>{esc(s["direction"])}: {esc(s["query"])} — {esc(s["at"])} ({"in project" if s["available"] else "no longer in project"})</li>' for s in c['searches'])+'</ul></article>')
    body.append('<h2>Bibliography</h2><p>Supplied citations are preserved; missing publication details are not invented. Check Chicago formatting against your edition.</p><ol>'+''.join(f'<li>{esc(r["citation"] or r["title"]+". "+r["url"])}</li>' for r in bibliography.values())+'</ol>')
    run=state.get('adaptive')
    if run:
        body.append('<h2>Adaptive investigation log</h2><p>'+esc(run['question'])+'</p><p>'+esc(run['reason'])+'</p><p>Resource use: '+esc(json.dumps(run['counters']))+'</p>')
        body.append('<h3>Investigative directions and project evidence gaps</h3><ul>'+''.join('<li>'+esc(t['query'])+' — '+esc(t['status'])+'. '+esc(t['reason'])+'</li>' for t in run['tasks'])+'</ul>')
        body.append('<h3>Reproducible searches</h3><ul>'+''.join('<li>'+esc(s['query'])+' — '+esc(s['status'])+' · '+esc(s['provider'])+' · '+esc(s.get('at','Time not recorded'))+'</li>' for s in run['search_log'])+'</ul>')
        body.append('<h3>Source-access outcomes</h3><ul>'+''.join('<li>'+esc(l.get('url',''))+' — '+esc(l['status'])+'</li>' for t in run['tasks'] for l in t['log'])+'</ul>')
        body.append('<h3>Citation trails</h3><p>Linked references do not establish agreement.</p><ul>'+''.join('<li>'+esc(e['source'])+' → '+esc(e['target'])+' · hop '+str(e['depth'])+'</li>' for e in run['citation_edges'])+'</ul>')
        if run.get('hypothesis_version'):
            body.append('<h2>Structured hypotheses</h2><p>Proposed relationships only. Exact quotations and automated proposition assessments do not establish independent corroboration or scholarly truth.</p>')
            for review in run.get('branch_reviews',[]):
                h=review['hypothesis']
                body.append('<article><h3>'+esc(review['title'])+'</h3><p>'+esc(h['statement'])+'</p><p>'+esc(h['significance'])+'</p><p>Verification: '+esc(h['verification_status'])+'</p>')
                for origin in h['origins']:
                    body.append('<blockquote>'+esc(origin['proposition']['quote'])+'</blockquote><p>'+esc(origin['url'])+' · '+esc(origin['quotation']['status'])+'</p>')
                for label,key in [('Evidence needed','supporting_evidence'),('Alternatives','alternatives'),('Counterevidence','counterevidence'),('Unresolved gaps','gaps')]:
                    body.append('<h4>'+label+'</h4><ul>'+''.join('<li>'+esc(x)+'</li>' for x in h[key])+'</ul>')
                body.append('<p>'+esc(h['constraints']['project_context'])+'</p><p>Source independence: '+esc(h['origin_independence'])+'</p></article>')
            body.append('<h3>Provisional proposition assessments</h3>')
            for comparison in run.get('proposition_checks',[]):
                for assessment in comparison['assessments']:
                    body.append('<section><p>'+esc(comparison['url'])+' · '+esc(assessment['status'])+' · unverified</p><p>Machine decision: '+esc(assessment.get('decision',{}).get('label','not recorded'))+' · Human review: '+esc(assessment.get('human_review_status','not_reviewed'))+'</p><p>Independence: '+esc(assessment['independence']['status'])+' · Context: '+esc(assessment.get('contextual_compatibility',{}).get('status','not_assessed'))+'</p>')
                    if assessment.get('passage'):body.append('<blockquote>'+esc(assessment['passage']['quote'])+'</blockquote>')
                    body.append('<p>'+esc(' '.join(assessment['reasons']))+'</p></section>')
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+esc(name)+' · Evidence dossier</title><style>body{max-width:860px;margin:3rem auto;padding:1.5rem;background:#faf6e9;color:#172b25;font:18px/1.65 Georgia,serif}h1,h2,h3{line-height:1.2}article{border-top:2px solid #947334;margin-top:3rem;padding-top:1.5rem}blockquote{border-left:3px solid #947334;padding-left:1rem;white-space:pre-wrap}aside{padding:1rem;background:#eee6d2;margin:.5rem 0}section{margin:2rem 0}small,a{overflow-wrap:anywhere}dt{font-weight:bold}@media print{body{background:white}article{break-before:page}}</style><body>'+''.join(body)+'</body></html>'
