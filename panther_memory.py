"""Owner-local reading history projected onto immutable Panther results."""
import json
import unicodedata
from collections import defaultdict

from historical_sources import source_identity


def _passage(p, reports):
    key = source_identity(p.get('url', ''))
    text = ' '.join(unicodedata.normalize('NFC', p.get('excerpt') or '').split())
    pos = p.get('provenance') or {}
    start, end = pos.get('start'), pos.get('end')
    span = None
    if isinstance(start, int) and isinstance(end, int) and 0 <= start < end:
        span = (pos.get('page'), start, end)
    sources = reports.get(p.get('report_id'), {}).get('sources', [])
    revision = next((s.get('version') for s in sources if key and s.get('identity') == key), None)
    return key, text, p.get('id'), span, revision


def _pair(b, reports):
    pair = b.get('evidence_pair')
    if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(p, dict) for p in pair):
        return ()
    return tuple(_passage(p, reports) for p in pair)


def _continuity(a, b):
    """Adjacent windows can overlap. A changed window is never an exact match."""
    key, text, pid, pos, version = a
    other, quote, previous, loc, revision = b
    if pid and pid == previous and text and text == quote:
        return 'same'
    if not key or key != other:
        return 'unknown' if text and text == quote else 'different'
    if not text or not quote:
        return 'unknown'
    if text == quote:
        return 'same'
    if version and revision and version != revision:
        return 'unknown'
    if not pos or not loc or (pos[0] is None) != (loc[0] is None):
        return 'unknown'
    if pos[0] == loc[0]:
        overlap = min(pos[2], loc[2]) - max(pos[1], loc[1])
        if overlap * 2 >= min(pos[2]-pos[1], loc[2]-loc[1]):
            return 'unknown'
    # A displaced or trimmed excerpt may share a long run of words even when
    # offsets no longer overlap. Use this only to withhold a novelty claim.
    def runs(s):
        words = s.casefold().split()
        return {tuple(words[i:i+6]) for i in range(len(words)-5)}
    x, y = runs(text), runs(quote)
    if x and y and len(x & y)*2 >= min(len(x), len(y)):
        return 'unknown'
    return 'different'


def _location(scope, seed, branch):
    folders = {r: f['id'] for f in scope['folders'] for r in f['report_ids']}
    targets = branch.get('target_report_ids') or (branch.get('graft_origins') or [[], []])[-1]
    if not targets or seed not in folders or any(r not in folders for r in targets):
        return 'unknown'
    return 'within' if any(folders[r] == folders[seed] for r in targets) else 'cross'


def _history(db, owner):
    # Only the logged-in owner's saved comparisons participate. Folder maps
    # predate Grafts and carry no implicit viewing or review events.
    for row in db.execute('SELECT map_json FROM folders WHERE owner=? AND map_json IS NOT NULL', (owner,)):
        yield None, {}, json.loads(row[0]).get('bridges', [])
    for row in db.execute('SELECT id,value FROM grafts WHERE owner=?', (owner,)):
        g = json.loads(row['value'])
        reports = g['scope']['reports']
        yield None, reports, (g.get('map') or {}).get('bridges', [])
        for h in db.execute('SELECT id,value FROM graft_hunts WHERE owner=? AND graft_id=?', (owner, row['id'])):
            snapshot = json.loads(h['value'])
            if snapshot['status'] == 'complete':
                yield h['id'], reports, snapshot['result']['bridges']


def project(db, owner, scope, hunt):
    events = defaultdict(set)
    for hid, cid, action in db.execute("""
        SELECT hunt_id,candidate_id,action FROM hunt_encounters WHERE owner=?
        UNION ALL SELECT hunt_id,candidate_id,'saved' FROM graft_hunt_reviews
        WHERE owner=? AND decision='kept_lead'""", (owner, owner)):
        events[hid, cid].add(action)
    result = {}
    pending = []
    for b in hunt['result']['bridges']:
        cid = b['id']
        pair = _pair(b, scope['reports'])
        state = result[cid] = dict(location=_location(scope, hunt['seed'], b),
            historical=False, familiar_sources=False, uncertain=False,
            shown=False, opened=False, saved=False)
        state['uncertain'] = not pair or not all(p[0] and p[1] for p in pair)
        for action in events[hunt['id'], cid]:
            state[action] = True
        if pair:
            pending.append((state, pair))
    for hid, reports, branches in _history(db, owner):
        if hid == hunt['id']:
            continue
        for old in branches:
            prior = _pair(old, reports)
            if not prior:
                continue
            for state, pair in pending:
                for left, right in (prior, prior[::-1]):
                    same_sources = pair[0][0] == left[0] and pair[1][0] == right[0]
                    state['familiar_sources'] |= same_sources
                    a = _continuity(pair[0], left)
                    if a == 'different':
                        continue
                    b = _continuity(pair[1], right)
                    if a == b == 'same':
                        state['historical'] = True
                        for action in events[hid, old.get('id')]:
                            state[action] = True
                    elif b != 'different':
                        state['uncertain'] = True
    for state in result.values():
        if state['historical'] or state['shown'] or state['opened'] or state['saved']:
            state['group'] = 'revisit'
            state['uncertain'] = False
        elif state['uncertain'] or state['location'] == 'unknown':
            state['group'] = 'uncertain'
        else:
            state['group'] = state['location']
    return result
