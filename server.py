"""HTTP bridge for local research and an authenticated, small-group shared service.

Run: python server.py  (then open http://127.0.0.1:8765)
Loopback is the default. Cloud containers use --shared behind an HTTPS proxy;
see CLOUD_SETUP.md for deployment, persistence, and network isolation.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import socket
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from allusion import AllusionAgent, AllusionReport, save_report
from access_control import AccessStore
from app_paths import ARCHIVE
from historical_sources import SOURCE_FOCI
from research_trails import branch_memory, validate_passage, passage_question, ResearchMemory
from search_intent import SearchIntent
from serendipity import discover as discover_serendipity, markdown as serendipity_markdown
from research_folders import FolderStore
from concordance import GraftStore, capture_scope, compare as compare_graft, relationship_graph, illuminate, hunt as hunt_graft, HUNT_VERSION
from investigation import InvestigationStore, decorate as investigation_view, retrieve as retrieve_evidence, find_claim, dossier, string as investigation_string
from adaptive_research import AdaptiveStore, plan as adaptive_plan, continue_plan, refine_plan, validate_refinement, options as adaptive_options, public_run, execute as execute_adaptive, report_for, report_display
from source_intake import validate as validate_source, make_report as supplied_report, lookup as lookup_citation

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "Allusion.html"
LOCK = threading.Lock()
JOBS: dict[str, dict] = {}
BUSY = threading.Semaphore(1)


def folder_store():
    return FolderStore(ARCHIVE/'.research-folders.sqlite3')


def investigation_store():
    return InvestigationStore(ARCHIVE/'.research-folders.sqlite3')


def adaptive_store():
    return AdaptiveStore(ARCHIVE/'.research-folders.sqlite3')


def graft_store():
    return GraftStore(ARCHIVE/'.research-folders.sqlite3')


def graft_scope(folder_owner, ids, owner=None, access=None):
    return capture_scope(folder_store(), folder_owner, ids, read_snapshot,
        lambda fid: investigation_store().get_state(folder_owner, fid)['profile'],
        lambda rid: not access or (access.active(owner) and access.owns_report(rid, owner)))


def run_graft(job_id, value, contexts, folder_owner, owner=None, access=None):
    store = graft_store()
    try:
        def progress(message):
            if access and not access.active(owner):
                raise PermissionError('Shared access is no longer active.')
            with LOCK: JOBS[job_id].update(message=message)
        mapping = compare_graft(value, contexts, progress=progress)
        current, _ = graft_scope(folder_owner, [f['id'] for f in value['scope']['folders']], owner, access)
        if current['version'] != value['scope']['version']:
            raise RuntimeError('The selected evidence changed during comparison. Prepare a new graft.')
        value.update(status='complete', map=mapping, error='')
        store.save(folder_owner, value, ['running'])
        with LOCK: JOBS[job_id].update(status='complete', message='Captured evidence compared', graft_id=value['id'])
    except Exception as exc:
        logging.exception('Graft comparison stopped')
        message = str(exc) if isinstance(exc, (RuntimeError, PermissionError, FileNotFoundError)) else 'Comparison stopped; the saved scope can be retried.'
        value.update(status='failed', error=message)
        store.save(folder_owner, value, ['running'])
        with LOCK: JOBS[job_id].update(status='failed', message=message)
    finally:
        BUSY.release()


def run_hunt(job_id,value,request,contexts,folder_owner,owner=None,access=None):
    store=graft_store()
    try:
        def progress(message):
            if access and not access.active(owner):raise PermissionError('Shared access is no longer active.')
            with LOCK:JOBS[job_id].update(message=message)
        result=hunt_graft(value,contexts,request,progress=progress)
        progress('Checking captured source versions')
        current,_=graft_scope(folder_owner,[f['id'] for f in value['scope']['folders']],owner,access)
        if current['version']!=request['scope_version']:raise RuntimeError('Sources changed during the hunt. Prepare a current graft; this attempt remains recorded.')
        request.update(status='complete',result=result);store.save_hunt(folder_owner,request)
        with LOCK:JOBS[job_id].update(status='complete',message='Captured passages ready for review',hunt_id=request['id'])
    except Exception as exc:
        logging.exception('Hunt stopped')
        message=str(exc) if isinstance(exc,(RuntimeError,PermissionError,FileNotFoundError)) else 'Hunt stopped; the attempt is retained and can be rerun explicitly.'
        request.update(status='failed',error=message);store.save_hunt(folder_owner,request)
        with LOCK:JOBS[job_id].update(status='failed',message=message)
    finally:BUSY.release()


def run_adaptive(folder_id,folder_owner,value,contexts,owner=None,access=None):
    agent=None;store=adaptive_store()
    try:
        def control():
            if access and not access.active(owner): return True
            current=store.get_run(folder_owner,folder_id,value['id'])
            return current is None or current['cancel_requested']
        agent=AllusionAgent(delay_seconds=0,timeout=10)
        agent.deep_pdf=True;agent.deep_source=True
        def checkpoint(state):
            stored=dict(state)
            if state['status']!='running':stored['status']='saving'
            store.save(folder_owner,folder_id,stored)
        execute_adaptive(value,contexts,agent,checkpoint,control)
    except Exception:
        value.update(status='failed',reason='Research stopped unexpectedly. Saved captures and reserved budgets are preserved; resume to retry.')
        logging.exception('Adaptive investigation stopped; checkpoints retained')
    finally:
        try:
            if value['captures'] or value.get('report_id') or value.get('research_memory'):
                # One stable report per run. Resume updates it, rather than filling
                # the project with one report per network request.
                report=report_for(value);rid='adaptive-'+value['id'];target=ARCHIVE/rid;target.mkdir(parents=True,exist_ok=True)
                temp=target/('data-'+uuid.uuid4().hex+'.tmp');temp.write_text(report.model_dump_json(indent=2),encoding='utf-8');temp.replace(target/'data.json')
                (target/'report.md').write_text(report.markdown,encoding='utf-8')
                if access: access.attach_report(rid,owner)
                try:
                    folder=folder_store().get(folder_owner,folder_id)
                    if rid not in folder['report_ids']:folder_store().add_report(folder_owner,folder_id,rid)
                    else:
                        with folder_store().connect() as db:
                            db.execute('UPDATE folders SET revision=revision+1 WHERE id=? AND owner=?',(folder_id,folder_owner))
                except (OSError,ValueError):
                    value['warnings'].append('Sources were saved to the library; the project was full or unavailable.')
                value['report_id']=rid
            store.save(folder_owner,folder_id,value)
            if access: access.history.finish(value.get('history_id',value['id']),'complete' if value['status']=='complete' else 'failed',value.get('report_id') or None)
        except Exception:
            logging.exception('Adaptive source export could not finish; run captures remain in its checkpoint')
            value.update(status='failed',reason='Source export could not finish. Captures remain in the checkpoint; resume to retry within the same budget.')
            try:store.save(folder_owner,folder_id,value)
            except Exception:logging.exception('Adaptive failure checkpoint could not be saved')
        try:
            if agent: agent.session.close()
        finally:BUSY.release()


def run_source_import(job_id, data, folder_id, folder_owner, owner=None, access=None):
    agent = None
    try:
        agent = AllusionAgent(delay_seconds=0)
        report = supplied_report(data, agent)
        if access and not access.active(owner):
            raise PermissionError('Shared access has been revoked or paused.')
        saved = save_report(report, report.topic)
        if access:
            access.attach_report(saved.parent.name, owner)
        result = {}
        try:
            folder_store().add_report(folder_owner, folder_id, saved.parent.name)
            result['folder_id'] = folder_id
        except (OSError, ValueError):
            result.update(map_status='failed', map_error='Your source was saved in the library, but its folder changed. Move the saved source into a folder to map it.')
        if access:
            access.history.finish(job_id, 'complete', saved.parent.name)
        with LOCK:
            JOBS[job_id].update(status='complete', report_id=saved.parent.name, message='Source saved. Open the folder map to compare its evidence.', **result)
    except Exception as exc:
        logging.exception('Source import failed')
        if access:
            access.history.finish(job_id, 'failed')
        with LOCK:
            JOBS[job_id].update(status='failed', message=str(exc) if isinstance(exc, (ValueError, PermissionError)) else 'Source import could not finish. Try a readable excerpt instead.')
    finally:
        if agent is not None:
            agent.session.close()
        BUSY.release()


def build_folder_map(job_id,folder_id,problem,folder_owner,owner=None,access=None):
    def progress(message):
        if access and not access.active(owner): raise PermissionError('Shared access has been revoked or paused.')
        with LOCK: JOBS[job_id].update(message=message)
    snapshot=folder_store().get(folder_owner,folder_id)
    research_profile=investigation_store().get_state(folder_owner,folder_id)['profile']
    if not problem.strip(): problem=research_profile['question']
    contexts=[]
    for report_id in snapshot['report_ids']:
        if access and not access.owns_report(report_id,owner): raise PermissionError('A folder report is no longer available to this account.')
        contexts.append({'id':report_id,'report':read_report(report_id)})
    if not 1<=len(contexts)<=30: raise RuntimeError('Map a folder containing 1–30 saved reports.')
    composite=contexts[0]['report'].model_copy(deep=True)
    composite.topic='Folder: '+snapshot['name'];composite.search_intent=None;composite.sources=[]
    progress('Pooling source evidence across '+str(len(contexts))+' reports')
    value=discover_serendipity(composite,problem,progress,research_contexts=contexts)
    value['collection']={'id':folder_id,'name':snapshot['name'],'revision':snapshot['revision'],'focus':problem.strip(),
                         'report_ids':snapshot['report_ids'],'topics':[c['report'].topic for c in contexts]}
    value['research_profile']=research_profile
    for branch in value.get('bridges',[]):
        if branch.get('hypothesis'):
            branch['hypothesis']['constraints']['project_context']=research_profile.get('context','')
    progress('Saving the folder map')
    if access and any(not access.owns_report(c['id'],owner) for c in contexts):
        raise PermissionError('A folder report is no longer available to this account.')
    folder_store().save_map(folder_owner,folder_id,snapshot['revision'],value)
    return value


def run_folder_map(job_id,folder_id,problem,folder_owner,owner=None,access=None):
    try:
        build_folder_map(job_id,folder_id,problem,folder_owner,owner,access)
        if access: access.history.finish(job_id,'complete')
        with LOCK: JOBS[job_id].update(status='complete',folder_id=folder_id,message='Folder map saved')
    except Exception as exc:
        logging.exception('Folder mapping failed')
        if access: access.history.finish(job_id,'failed')
        message=str(exc) if isinstance(exc,(RuntimeError,PermissionError)) else 'The folder map could not finish. Your reports and previous map remain available.'
        with LOCK: JOBS[job_id].update(status='failed',message=message)
    finally: BUSY.release()


def report_json(report_id: str):
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,120}", report_id):
        raise FileNotFoundError("Unknown report")
    return (ARCHIVE / report_id / "data.json").read_text(encoding="utf-8")


def read_snapshot(report_id: str):
    raw = report_json(report_id)
    report = AllusionReport.model_validate_json(raw)
    # Preserve existing scope and source fingerprints across schema retirement.
    # Old fields participate only in hashing, never in retrieval or display.
    return report, json.loads(raw) if '"news_options":' in raw else None


def read_report(report_id: str) -> AllusionReport:
    return AllusionReport.model_validate_json(report_json(report_id))


def run_research(job_id: str, topic: str, limit: int, social: bool, owner=None, access=None, source_focus="all", memory=None, previous_sources=None, search_intent=None, folder_id=None, refresh_map=True, investigation=None) -> None:
    agent = None
    try:
        def progress(message: str, completed: int, total: int) -> None:
            if access and not access.active(owner):
                raise PermissionError("Shared access has been revoked or paused.")
            with LOCK:
                JOBS[job_id].update(message=message, completed=completed, total=total)

        agent = AllusionAgent(include_social=social)
        options = {"source_focus": source_focus} if source_focus != "all" else {}
        if search_intent is not None:
            options['search_intent'] = search_intent
        if memory is not None:
            options.update(research_memory=memory, previous_sources=previous_sources)
        report = agent.explore(topic, max_results=limit, progress=progress, **options)
        progress("Saving research", len(report.sources), len(report.sources))
        saved = save_report(report, topic)
        if access:
            access.attach_report(saved.parent.name, owner)
        folder_result={}
        if folder_id:
            folder_owner='shared:'+owner if access else 'local'
            try:
                progress('Adding the new research to its folder',len(report.sources),len(report.sources))
                folder_store().add_report(folder_owner,folder_id,saved.parent.name)
                folder_result['folder_id']=folder_id
                if investigation:
                    investigation_store().record_search(folder_owner,folder_id,investigation['claim_id'],investigation['direction'],topic,saved.parent.name)
                if refresh_map:
                    snapshot=folder_store().get(folder_owner,folder_id)
                    focus=((snapshot.get('map') or {}).get('collection') or {}).get('focus','')
                    progress('Research saved. Refreshing the folder map',len(report.sources),len(report.sources))
                    build_folder_map(job_id,folder_id,focus,folder_owner,owner,access)
                    folder_result['map_status']='complete'
                else:
                    folder_result['map_status']='not_requested'
            except Exception:
                logging.exception('Research saved, but folder update could not finish')
                folder_result.update(map_status='failed',map_error='Your research was saved, but the folder map could not refresh. Check the folder and rebuild its map; any previous map is preserved.')
        if access:
            access.history.finish(job_id, 'complete', saved.parent.name)
        with LOCK:
            JOBS[job_id].update(status='complete',report_id=saved.parent.name,
                               message='Research and folder map saved' if folder_result.get('map_status')=='complete' else 'Research saved',**folder_result)
    except Exception as exc:
        logging.exception("Research failed")
        if access:
            try:
                access.history.finish(job_id, "cancelled" if isinstance(exc, PermissionError) else "failed")
            except Exception:
                logging.exception("Could not update research history")
        with LOCK:
            JOBS[job_id].update(status="failed", message="Research could not finish. Please try again.")
    finally:
        if agent is not None:
            agent.session.close()
        BUSY.release()


def save_serendipity(report_id, report, value):
    """Replace only derived map data; the original research and ownership survive."""
    marker='\n\n<!-- allusion-serendipity -->'
    report.serendipity=value
    report.markdown=report.markdown.split(marker)[0]
    if value is not None:
        report.markdown+=marker+'\n'+serendipity_markdown(value)
    folder=ARCHIVE/report_id
    temporary=folder/('map-'+uuid.uuid4().hex+'.tmp')
    temporary.write_text(report.model_dump_json(indent=2),encoding='utf-8')
    temporary.replace(folder/'data.json')
    (folder/'report.md').write_text(report.markdown,encoding='utf-8')


def run_serendipity(job_id, report_id, problem, owner=None, access=None):
    try:
        def progress(message):
            if access and not access.active(owner):
                raise PermissionError('Shared access has been revoked or paused.')
            with LOCK:
                JOBS[job_id].update(message=message)
        progress('Preparing the local semantic model')
        report=read_report(report_id)
        report.serendipity=discover_serendipity(report,problem,progress)
        progress('Saving the evidence behind the map')
        save_serendipity(report_id,report,report.serendipity)
        if access:
            access.history.finish(job_id,'complete',report_id)
        with LOCK:
            JOBS[job_id].update(status='complete',report_id=report_id,message='Serendipity map saved')
    except Exception as exc:
        logging.exception('Serendipity mapping failed')
        message=str(exc) if isinstance(exc,(RuntimeError,PermissionError)) else 'The map could not finish. Your previous map and research remain available.'
        if access:
            access.history.finish(job_id,'failed')
        with LOCK:
            JOBS[job_id].update(status='failed',message=message)
    finally:
        BUSY.release()


class Handler(BaseHTTPRequestHandler):
    def checked_graft(self, gid):
        value = graft_store().get_graft(self.folder_owner, gid)
        if self.access and any(not self.access.owns_report(rid, self.owner) for rid in value['scope']['reports']):
            raise FileNotFoundError('Comparison evidence is no longer available to this account.')
        try:
            scope, _ = graft_scope(self.folder_owner, [f['id'] for f in value['scope']['folders']], self.owner, self.access)
            value['stale'] = scope['version'] != value['scope']['version']
            value['current_names'] = {f['id']:f['name'] for f in scope['folders']}
        except (OSError, ValueError):
            value['stale'] = True
        value['kept_hunt_branches']=graft_store().kept_hunt_branches(self.folder_owner,gid)
        value['hunts']=[{k:h[k] for k in ('id','seed','focus','adventure','created','status','scope_version')} for h in graft_store().hunts(self.folder_owner,gid)]
        value['graph'] = relationship_graph(value)
        return value

    def graft_request(self, data):
        action = data.get('action')
        if action == 'source_trails':
            from scholarly_acquisition import citation_trails
            folder = self.checked_folder(data.get('folder_id'))
            rid = data.get('report_id')
            if (not isinstance(rid, str) or not rid.startswith('adaptive-')
                    or rid not in folder['report_ids']):
                raise ValueError('Select a saved investigation in this folder.')
            if data.get('graft_id'):
                graft = self.checked_graft(data['graft_id'])
                if graft['stale'] or rid not in graft['scope']['reports']:
                    raise ValueError('Select a current Graft before opening its sources.')
            run = adaptive_store().get_run(self.folder_owner, folder['id'], rid.removeprefix('adaptive-'))
            if not run or run.get('report_id') != rid:
                raise ValueError('This report has no matching citation record in its current folder.')
            self.json(200, dict(report_id=rid, **citation_trails(run)))
            return
        if action == 'hunt_readiness':
            graft = graft_store().get_graft(self.folder_owner, data.get('graft_id'))
            scope, contexts = graft_scope(self.folder_owner, [f['id'] for f in graft['scope']['folders']], self.owner, self.access)
            if scope['version'] != graft['scope']['version']:
                raise RuntimeError('The folder contents changed. Choose the folders again.')
            from concordance import hunt_readiness
            self.json(200, dict(scope_version=scope['version'], leaves=hunt_readiness(contexts, scope['folders'])))
            return
        if action == 'prepare':
            scope, _ = graft_scope(self.folder_owner, data.get('folder_ids'), self.owner, self.access)
            value = graft_store().create(self.folder_owner, scope, data.get('focus', ''), data.get('parent_id', ''))
            self.json(200, value)
            return
        value = self.checked_graft(data.get('graft_id'))
        if action in ('hunt','get_hunt','review_hunt','hunt_encounter'):
            store=graft_store()
            if action=='hunt_encounter':
                self.json(200,store.encounter(self.folder_owner,value['id'],data.get('hunt_id'),
                                              data.get('candidate_ids'),data.get('event')))
                return
            if action=='get_hunt':
                self.json(200,store.hunt(self.folder_owner,value['id'],data.get('hunt_id')));return
            if action=='review_hunt':
                if value['stale']:raise RuntimeError('This graft is historical. Refine its scope before recording a new decision.')
                self.json(200,store.review_hunt(self.folder_owner,value['id'],data.get('hunt_id'),data.get('candidate_id'),data.get('decision')));return
            if data.get('approved') is not True:raise ValueError('Explicitly approve hunting through this selected captured corpus.')
            if value['stale']:raise RuntimeError('This graft is historical. Refine its scope before a new hunt.')
            seed=data.get('seed');focus=data.get('focus','');adventure=data.get('adventure','balanced')
            if not isinstance(seed,str) or seed not in value['scope']['reports']:raise ValueError('Choose an investigation in this graft.')
            if not isinstance(focus,str) or len(focus)>2000 or adventure not in ('nearby','balanced','adventurous'):raise ValueError('Invalid hunt question or discovery balance.')
            if not data.get('rerun'):
                cached=next((h for h in store.hunts(self.folder_owner,value['id']) if h['status']=='complete' and h['seed']==seed and h['focus']==focus.strip() and h['adventure']==adventure and h['scope_version']==value['scope']['version'] and h['algorithm_version']==HUNT_VERSION),None)
                if cached:self.json(200,dict(hunt_id=cached['id'],cached=True));return
            scope,contexts=graft_scope(self.folder_owner,[f['id'] for f in value['scope']['folders']],self.owner,self.access)
            if scope['version']!=value['scope']['version']:raise RuntimeError('The corpus changed. Prepare a current graft.')
            if not BUSY.acquire(False):raise RuntimeError('Wait for the current exploration to finish.')
            try:
                request=store.create_hunt(self.folder_owner,value,seed,focus,adventure);job_id=uuid.uuid4().hex
                with LOCK:
                    while len(JOBS)>=20:JOBS.pop(next(iter(JOBS)))
                    JOBS[job_id]=dict(status='running',message='Preparing the Panther’s Hunt',owner=self.owner,hunt_id=request['id'])
                threading.Thread(target=run_hunt,args=(job_id,value,request,contexts,self.folder_owner,self.owner,self.access),daemon=True).start()
            except Exception:
                if 'request' in locals():
                    request.update(status='failed',error='The local worker could not start. Retry explicitly.')
                    store.save_hunt(self.folder_owner,request)
                BUSY.release();raise
            self.json(202,dict(job_id=job_id,hunt_id=request['id']));return
        if action == 'illuminate':
            self.json(200, {**illuminate(value['graph'], data.get('seed')), 'stale':value['stale'],
                            'scope_version':value['scope']['version']})
            return
        if action != 'run' or data.get('approved') is not True:
            raise ValueError('Explicitly approve comparing the selected captured evidence.')
        if value['stale']:
            raise RuntimeError('The evidence scope has changed. Prepare a new graft; this saved comparison is retained.')
        if value['status'] not in ('draft', 'failed', 'interrupted'):
            raise RuntimeError('This comparison is already running or complete. Refine it to save another version.')
        scope, contexts = graft_scope(self.folder_owner, [f['id'] for f in value['scope']['folders']], self.owner, self.access)
        if scope['version'] != value['scope']['version']:
            raise RuntimeError('The selected sources changed. Prepare a new graft.')
        if not BUSY.acquire(False):
            raise RuntimeError('Wait for the current exploration to finish.')
        previous = value['status']
        try:
            value.update(status='running', error='')
            graft_store().save(self.folder_owner, value, [previous])
            job_id = uuid.uuid4().hex
            with LOCK:
                while len(JOBS) >= 20: JOBS.pop(next(iter(JOBS)))
                JOBS[job_id] = dict(status='running', message='Comparing captured evidence', owner=self.owner, graft_id=value['id'])
            threading.Thread(target=run_graft, args=(job_id, value, contexts, self.folder_owner, self.owner, self.access), daemon=True).start()
        except Exception:
            BUSY.release()
            raise
        self.json(202, dict(job_id=job_id))

    def source_request(self, data):
        if self.path == '/api/source-lookup':
            citation = data.get('citation')
            if not isinstance(citation, str) or not 12 <= len(citation) <= 4000:
                raise ValueError('Paste a citation of 12–4000 characters.')
            if not BUSY.acquire(blocking=False):
                self.json(409, {'error': 'Wait for the current exploration to finish.'})
                return
            agent = None
            try:
                agent = AllusionAgent(delay_seconds=0)
                result = lookup_citation(citation, agent)
                if self.access and not self.access.active(self.owner):
                    self.json(403, {'error': 'Shared access is no longer active.'})
                    return
                self.json(200, result)
            finally:
                if agent is not None: agent.session.close()
                BUSY.release()
            return
        folder = self.checked_folder(data.get('folder_id'))
        if len(folder['report_ids']) >= 30:
            raise ValueError('This folder already has 30 reports. Choose another folder.')
        validated = validate_source(data)
        if not BUSY.acquire(blocking=False):
            self.json(409, {'error': 'Wait for the current exploration to finish.'})
            return
        job_id = uuid.uuid4().hex
        try:
            if self.access:
                if self.access.history.recent_count(self.owner) >= 20:
                    BUSY.release()
                    self.json(429, {'error': 'This key has reached 20 runs in the past hour.'})
                    return
                self.access.history.start(job_id, self.owner, 'Source: ' + validated['question'], 'all')
            with LOCK:
                while len(JOBS) >= 20: JOBS.pop(next(iter(JOBS)))
                JOBS[job_id] = {'status': 'running', 'message': 'Reading and assessing your source', 'owner': self.owner}
            threading.Thread(target=run_source_import, args=(job_id, validated, folder['id'], self.folder_owner, self.owner, self.access), daemon=True).start()
        except Exception:
            BUSY.release()
            raise
        self.json(202, {'job_id': job_id})

    @property
    def folder_owner(self):
        return 'shared:'+self.owner if self.access else 'local'

    def checked_folder(self,folder_id):
        if not isinstance(folder_id,str) or not re.fullmatch(r'[a-f0-9]{32}',folder_id):
            raise ValueError('Choose an available folder.')
        folder=folder_store().get(self.folder_owner,folder_id)
        ids=folder['report_ids']+((folder['map'] or {}).get('collection',{}).get('report_ids',[]))
        if self.access and any(not self.access.owns_report(rid,self.owner) for rid in ids):
            raise FileNotFoundError('Folder not found.')
        return folder

    def investigation_context(self, folder_id):
        folder = self.checked_folder(folder_id)
        contexts = [{'id':rid,'report':read_report(rid)} for rid in folder['report_ids']]
        return folder, contexts

    def investigation_request(self, data):
        folder, contexts = self.investigation_context(data.get('folder_id'))
        store = investigation_store()
        action = data.get('action')
        state = store.get_state(self.folder_owner, folder['id'])
        if action == 'find':
            c = find_claim(state, data.get('claim_id'))
            query = investigation_string(data.get('query',c['text']), 2000, 'Evidence query', True)
            semantic = data.get('semantic',False)
            if type(semantic) is not bool: raise ValueError('Choose a valid semantic-search setting.')
            if not BUSY.acquire(False):
                self.json(409, {'error':'Another exploration is running. Try evidence search when it finishes.'});return
            try:
                self.json(200,retrieve_evidence(contexts,query,state['profile'],semantic))
            finally: BUSY.release()
        else:
            state = store.mutate(self.folder_owner,folder['id'],data.get('revision'),action,data,contexts)
            self.json(200,investigation_view(state,contexts))

    def adaptive_request(self,data):
        folder,contexts=self.investigation_context(data.get('folder_id'));store=adaptive_store();action=data.get('action')
        if action=='review_hypotheses':
            from hypothesis import attach
            from copy import deepcopy
            if not folder.get('map'):raise ValueError('Build a project map first.')
            mapping=attach(deepcopy(folder['map']),[d for c in contexts for d in c['report'].sources],investigation_store().get_state(self.folder_owner,folder['id'])['profile'])
            folder_store().save_map(self.folder_owner,folder['id'],folder['revision'],mapping,refresh=False)
            self.json(200,mapping);return
        if action in ('plan_branches','plan_hypotheses'):
            from scholarly_acquisition import plan_branches,plan_hypotheses
            planner=plan_hypotheses if action=='plan_hypotheses' else plan_branches
            value=planner(investigation_store().get_state(self.folder_owner,folder['id']),contexts,
                                adaptive_options(data),folder.get('map'),data.get('branch_ids'),store.get_run(self.folder_owner,folder['id']))
            store.create_run(self.folder_owner,folder['id'],value)
        elif action=='plan':
            settings=adaptive_options(data)
            previous=store.get_run(self.folder_owner,folder['id'])
            if previous and previous['status'] in {'running','saving'}:raise RuntimeError('Pause the active investigation before preparing another plan.')
            state=investigation_store().get_state(self.folder_owner,folder['id'])
            if 'question' in data:
                question=investigation_string(data['question'],2000,'Research question',True)
                if question!=state['profile']['question']:
                    state=investigation_store().mutate(self.folder_owner,folder['id'],data.get('revision'),'profile',
                        dict(state['profile'],question=question),contexts)
            value=adaptive_plan(state,contexts,settings)
            store.create_run(self.folder_owner,folder['id'],value)
        elif action=='refine':
            parent_id=data.get('parent_report_id')
            if not isinstance(parent_id,str) or parent_id not in folder['report_ids']:
                raise ValueError('Choose a parent investigation in this project.')
            previous=store.get_run(self.folder_owner,folder['id'],parent_id.removeprefix('adaptive-')) if parent_id.startswith('adaptive-') else None
            settings_data=dict(data)
            if 'source_focus' not in settings_data:
                parent=next(c['report'] for c in contexts if c['id']==parent_id)
                settings_data['source_focus']=parent.source_focus
            value=refine_plan(investigation_store().get_state(self.folder_owner,folder['id']),contexts,
                              adaptive_options(settings_data),parent_id,data.get('direction'),data.get('question'),data.get('mode'),previous)
            store.create_run(self.folder_owner,folder['id'],value)
        elif action=='continue':
            previous=store.get_run(self.folder_owner,folder['id'])
            if not previous or previous['id']!=data.get('run_id'):raise RuntimeError('This run changed. Refresh before continuing.')
            state=investigation_store().get_state(self.folder_owner,folder['id'])
            value=continue_plan(state,contexts,adaptive_options(data),previous)
            store.create_run(self.folder_owner,folder['id'],value)
        elif action in ('cancel','decision'):
            value=store.command(self.folder_owner,folder['id'],data.get('run_id'),data)
        elif action in ('start','recheck_acquisition'):
            candidate=store.get_run(self.folder_owner,folder['id'],data.get('run_id'))
            if candidate:validate_refinement(candidate,investigation_store().get_state(self.folder_owner,folder['id']),contexts)
            if len(folder['report_ids'])>=30:
                previous=store.get_run(self.folder_owner,folder['id'],data.get('run_id'))
                if not previous or previous.get('report_id') not in folder['report_ids']:raise ValueError('This project is full. Move a report before starting another investigation.')
            if not BUSY.acquire(False):
                self.json(409,{'error':'Another exploration is running. Wait for it to finish.'});return
            try:
                if self.access and self.access.history.recent_count(self.owner)>=20:
                    raise ValueError('This account has reached its hourly research-run limit.')
                value=store.start(self.folder_owner,folder['id'],data.get('run_id'),recheck=action=='recheck_acquisition')
                if self.access:
                    value['history_id']=uuid.uuid4().hex
                    self.access.history.start(value['history_id'],self.owner,'Adaptive: '+value['question'],value['settings']['source_focus'])
                    store.save(self.folder_owner,folder['id'],value)
                threading.Thread(target=run_adaptive,args=(folder['id'],self.folder_owner,value,contexts,self.owner,self.access),daemon=True).start()
            except Exception:
                if 'value' in locals() and value.get('status')=='running':
                    value.update(status='failed',reason='The run could not start. Resume after resolving the reported error.')
                    store.save(self.folder_owner,folder['id'],value)
                BUSY.release();raise
        else: raise ValueError('Choose a research-plan action.')
        self.json(200,public_run(value))

    def change_folders(self,data):
        store=folder_store();action=data.get('action');ids=data.get('report_ids',[])
        receipt=None
        if action=='undo_move':
            previous=data.get('receipt')
            if not isinstance(previous,dict) or not isinstance(previous.get('before'),dict): raise ValueError('Choose a recent move to undo.')
            ids=list(previous['before'])
        if not isinstance(action,str): raise ValueError('Choose a folder action.')
        if not isinstance(ids,list) or len(ids)>200 or any(not isinstance(i,str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,120}',i) for i in ids):
            raise ValueError('Choose up to 200 saved reports.')
        ids=list(dict.fromkeys(ids))
        for report_id in ids:
            if self.access and not self.access.owns_report(report_id,self.owner): raise FileNotFoundError('Report not found.')
            read_report(report_id)
        key=data.get('folder_id')
        if action=='create': key=store.create(self.folder_owner,data.get('name'),ids)
        elif action=='move':
            if not ids: raise ValueError('Select at least one saved report.')
            if key is not None: self.checked_folder(key)
            receipt=store.move(self.folder_owner,ids,key)
        elif action=='undo_move':
            store.restore_move(self.folder_owner,previous)
        elif action in {'rename','remove'}:
            self.checked_folder(key)
            if action=='rename': store.rename(self.folder_owner,key,data.get('name'))
            else: store.remove(self.folder_owner,key)
        else: raise ValueError('Choose create, rename, move or remove.')
        self.json(200,{'folder_id':key,'folders':store.list(self.folder_owner),'move_receipt':receipt})

    def folder_map_request(self,data):
        if data.get('report_id') is not None: raise ValueError('Choose either a report or a folder.')
        folder=self.checked_folder(data.get('folder_id'));action=data.get('action','build');problem=data.get('problem','')
        if not isinstance(problem,str) or len(problem)>2000: raise ValueError('Use a map focus of at most 2,000 characters.')
        if action not in ('build','clear','rename_branch'): raise ValueError('Choose build, clear or rename_branch for the map.')
        if action=='build' and not 1<=len(folder['report_ids'])<=30: raise ValueError('Map a folder containing 1–30 saved reports.')
        if not BUSY.acquire(blocking=False):
            self.json(409,{'error':'An exploration is already running. Try again when it finishes.'});return
        if action=='rename_branch':
            try:
                folder_store().rename_branch(self.folder_owner,folder['id'],data.get('branch_id'),data.get('name_key'),data.get('label'))
                self.json(200,{'map':self.checked_folder(folder['id'])['map']})
            finally: BUSY.release()
            return
        if action=='clear':
            try:
                folder_store().save_map(self.folder_owner,folder['id'],folder['revision'],None)
                self.json(200,{'cleared':True,'folder_id':folder['id']})
            finally: BUSY.release()
            return
        job_id=uuid.uuid4().hex
        try:
            if self.access: self.access.history.start(job_id,self.owner,'Folder map: '+folder['name'],'all')
            with LOCK:
                while len(JOBS)>=20: JOBS.pop(next(iter(JOBS)))
                JOBS[job_id]={'status':'running','message':'Pooling folder research','owner':self.owner,'kind':'serendipity'}
            threading.Thread(target=run_folder_map,args=(job_id,folder['id'],problem,self.folder_owner,self.owner,self.access),daemon=True).start()
        except Exception:
            BUSY.release();raise
        self.json(202,{'job_id':job_id})

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    @property
    def access(self):
        return getattr(self.server, "access_store", None)

    def token(self):
        header = self.headers.get("Authorization", "")
        return header[7:] if header.startswith("Bearer ") else ""

    def authorized(self):
        if not self.access:
            self.owner = None
            return True
        self.owner = self.access.identify(self.token())
        if not self.owner:
            self.json(401, {"error": "Shared access is unavailable. Your key may be invalid, revoked, or temporarily paused."})
            return False
        return True

    def send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status: int, data: object) -> None:
        self.send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def trusted_request(self) -> bool:
        # Reject cross-site requests and DNS rebinding against this local service.
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        public_url = getattr(self.server, "public_url", None)
        origins = {f"http://{host}" for host in hosts}
        if public_url:
            hosts.add(urlparse(public_url).netloc)
            origins.add(public_url)
        if self.headers.get("Host") not in hosts:
            return False
        origin = self.headers.get("Origin")
        return (not origin or origin in origins) and self.headers.get("Sec-Fetch-Site") != "cross-site"

    def do_GET(self) -> None:
        if not self.trusted_request():
            self.json(403, {"error": "Open Allusion from its local address."})
            return
        path = urlparse(self.path).path
        if path.startswith("/api/admin"):
            if not self.access or not self.access.is_admin(self.token()):
                self.json(401, {"error": "An owner key is required."})
            elif path == "/api/admin":
                self.json(200, self.access.summary())
            elif path == "/api/admin/history":
                params = parse_qs(urlparse(self.path).query)
                try:
                    offset = int(params.get("offset", ["0"])[0])
                    if not 0 <= offset <= 10000000:
                        raise ValueError()
                    self.json(200, self.access.history.list(
                        recipient=params.get("recipient", [""])[0],
                        query=params.get("q", [""])[0][:4000], offset=offset))
                except ValueError:
                    self.json(400, {"error": "Invalid history offset."})
            elif path.startswith("/api/admin/reports/"):
                report_id = path.removeprefix("/api/admin/reports/")
                try:
                    if not self.access.shared_report(report_id):
                        raise FileNotFoundError()
                    self.json(200, read_report(report_id).model_dump())
                except (OSError, ValueError):
                    self.json(404, {"error": "Shared report not found."})
            else:
                self.json(404, {"error": "Not found"})
            return
        if path.startswith("/api/") and path != "/api/health" and not self.authorized():
            return
        if path.rstrip('/').lower() in {'/dispatches','/news'}:
            self.send_response(302)
            self.send_header('Location', '/#projects')
            self.end_headers()
            return
        if path in {"/", "/Allusion.html"}:
            self.send(200, HTML.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/health":
            from app_paths import workspace_id
            self.json(200, {"app": "allusion", "version": 4, "workspace": workspace_id(), "shared": bool(self.access), "owner_history": bool(self.access)})
        elif path == '/api/models':
            from nli_local import status
            self.json(200,status())
        elif path == '/api/folders':
            self.json(200,folder_store().list(self.folder_owner))
        elif path == '/api/grafts':
            values = graft_store().list_grafts(self.folder_owner)
            if self.access:
                values = [v for v in values if all(self.access.owns_report(rid, self.owner)
                    for rid in graft_store().get_graft(self.folder_owner, v['id'])['scope']['reports'])]
            self.json(200, values)
        elif path.startswith('/api/grafts/'):
            try: self.json(200, self.checked_graft(path.removeprefix('/api/grafts/')))
            except (OSError, ValueError): self.json(404, {'error':'Comparison or evidence is unavailable.'})
        elif path.startswith('/api/adaptive/'):
            try:
                folder=self.checked_folder(path.removeprefix('/api/adaptive/'))
                run_id=parse_qs(urlparse(self.path).query).get('run_id',[None])[0]
                value=adaptive_store().get_run(self.folder_owner,folder['id'],run_id)
                if run_id and value is None:raise ValueError('Run not found in this project.')
                self.json(200,public_run(value))
            except (OSError,ValueError):self.json(404,{'error':'Project not found.'})
        elif path.startswith('/api/investigations/'):
            try:
                key = path.removeprefix('/api/investigations/')
                folder, contexts = self.investigation_context(key)
                state = investigation_view(investigation_store().get_state(self.folder_owner,key),contexts)
                state['adaptive']=public_run(adaptive_store().get_run(self.folder_owner,key))
                if parse_qs(urlparse(self.path).query).get('history') == ['1']:
                    state['audit_versions']=investigation_store().versions(self.folder_owner,key)
                if parse_qs(urlparse(self.path).query).get('format') == ['html']:
                    self.send(200,dossier(state,folder['name']).encode('utf-8'),'text/html; charset=utf-8')
                else:
                    self.json(200,state)
            except (OSError,ValueError): self.json(404,{'error':'Project or evidence is unavailable.'})
        elif path.startswith('/api/folders/'):
            try:
                self.json(200,self.checked_folder(path.removeprefix('/api/folders/')))
            except (OSError,ValueError): self.json(404,{'error':'Folder not found.'})
        elif path.startswith('/api/serendipity/'):
            report_id=path.removeprefix('/api/serendipity/')
            if self.access and not self.access.owns_report(report_id,self.owner):
                self.json(404, {'error':'Report not found.'})
                return
            try:
                self.json(200, {'map':read_report(report_id).serendipity})
            except (OSError,ValueError):
                self.json(404, {'error':'Report not found.'})
        elif path == "/admin" and self.access:
            self.send(200, (ROOT / "web" / "admin.html").read_bytes(), "text/html; charset=utf-8")
        elif path in {"/download/Allusion-Windows-Mac.zip", "/download/Allusion-Windows.zip"} and not self.access:
            from build_package import package_bytes
            self.send(200, package_bytes(), "application/zip")
        elif path == "/api/reports":
            reports = []
            titles=folder_store().report_titles(self.folder_owner)
            for folder in sorted(ARCHIVE.glob("*"), reverse=True):
                if not folder.is_dir():
                    continue
                if self.access and not self.access.owns_report(folder.name, self.owner):
                    continue
                try:
                    report = read_report(folder.name)
                    reports.append({"id": folder.name, "topic": report.topic,
                                    "generated_at": report.generated_at, "sources": len(report.sources),
                                    "root_report_id": report.research_memory.root_report_id or folder.name,
                                    "parent_report_id": report.research_memory.parent_report_id,
                                    "depth": report.research_memory.depth})
                    reports[-1]['has_serendipity']=report.serendipity is not None
                    supplied=report.sources[0] if len(report.sources)==1 and report.sources[0].supplied_source else None
                    reports[-1]['item_kind']='source' if supplied else 'question'
                    reports[-1]['source_titles']=[s.title[:500] for s in report.sources]
                    if folder.name.startswith('adaptive-') and not supplied:
                        reports[-1].update(report_display(report))
                    if supplied:
                        reports[-1]['title']=supplied.supplied_source.get('title') or supplied.title
                        extraction=supplied.extraction or {}
                        reports[-1]['coverage']=('PDF text · captured pages only' if extraction.get('format')=='pdf'
                                                else 'Supplied excerpt · original coverage unknown' if supplied.supplied_source.get('kind')=='text'
                                                else 'Captured page text · original coverage unknown')
                except (OSError, ValueError):
                    continue
            for item in reports:
                item['display_title']=titles.get(item['id'],'')
                if item['display_title']:item['title']=item['display_title']
            self.json(200, reports)
        elif path.startswith("/api/reports/"):
            if self.access and not self.access.owns_report(path.removeprefix("/api/reports/"), self.owner):
                self.json(404, {"error": "Report not found."})
                return
            try:
                report_id=path.removeprefix('/api/reports/')
                value=read_report(report_id).model_dump()
                value['display_title']=folder_store().report_titles(self.folder_owner).get(report_id,'')
                self.json(200,value)
            except (OSError, ValueError):
                self.json(404, {"error": "This report could not be opened."})
        elif path.startswith("/api/jobs/"):
            with LOCK:
                job = dict(JOBS.get(path.removeprefix("/api/jobs/"), {}))
            if self.access and job.get("owner") != self.owner:
                job = {}
            job.pop("owner", None)
            self.json(200 if job else 404, job or {"error": "Research job not found. The server may have restarted."})
        elif path == "/favicon.ico":
            self.send(204, b"", "image/x-icon")
        else:
            self.json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if not self.trusted_request():
            self.json(403, {"error": "Cross-site research requests are not allowed."})
            return
        if self.path == "/api/admin":
            if not self.access or not self.access.is_admin(self.token()):
                self.json(401, {"error": "An owner key is required."})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096 or self.headers.get_content_type() != "application/json":
                    raise ValueError("Send a JSON admin request smaller than 4 KB.")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError("Expected an admin request.")
                action = data.get("action")
                result = None
                if action == "issue":
                    result = self.access.issue(data.get("label"))
                elif action == "revoke" and isinstance(data.get("id"), str):
                    self.access.revoke(data["id"])
                elif action == "disable":
                    self.access.set_disabled(data.get("disabled"))
                elif action == "block" and isinstance(data.get("id"), str):
                    self.access.set_blocked(data["id"], data.get("blocked"))
                else:
                    raise ValueError("Unknown action.")
                self.json(200, result or self.access.summary())
            except (ValueError, UnicodeDecodeError) as exc:
                self.json(400, {"error": str(exc)})
            return
        if not self.authorized():
            return
        if self.path not in {"/api/research", '/api/serendipity','/api/folders','/api/sources','/api/source-lookup','/api/investigations','/api/adaptive','/api/report-title','/api/grafts'}:
            self.json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            maximum = 12 * 1024 * 1024 if self.path == '/api/sources' else 16384
            if not 0 < length <= maximum or self.headers.get_content_type() != "application/json":
                raise ValueError('Send a JSON request within the size limit (12 MB for source imports; 16 KB otherwise).')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a research request.")
            if self.path=='/api/report-title':
                report_id=data.get('report_id')
                if not isinstance(report_id,str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,120}',report_id):
                    raise ValueError('Choose a saved investigation.')
                if self.access and not self.access.owns_report(report_id,self.owner):
                    self.json(404,{'error':'Report not found.'});return
                try:read_report(report_id)
                except (OSError,ValueError):
                    self.json(404,{'error':'Report not found.'});return
                title=folder_store().rename_report(self.folder_owner,report_id,data.get('title'))
                self.json(200,{'report_id':report_id,'display_title':title});return
            if self.path == '/api/adaptive':
                try:self.adaptive_request(data)
                except FileNotFoundError:self.json(404,{'error':'Project or run not found.'})
                except RuntimeError as exc:self.json(409,{'error':str(exc)})
                return
            if self.path == '/api/grafts':
                try: self.graft_request(data)
                except FileNotFoundError: self.json(404, {'error':'Selected research is unavailable.'})
                except RuntimeError as exc: self.json(409, {'error':str(exc)})
                return
            if self.path == '/api/investigations':
                try: self.investigation_request(data)
                except FileNotFoundError: self.json(404,{'error':'Project or evidence not found.'})
                except RuntimeError as exc: self.json(409,{'error':str(exc)})
                return
            if self.path in {'/api/sources', '/api/source-lookup'}:
                try: self.source_request(data)
                except FileNotFoundError: self.json(404, {'error': 'Folder not found.'})
                return
            if self.path=='/api/folders' or (self.path=='/api/serendipity' and 'folder_id' in data):
                try:
                    if self.path=='/api/folders': self.change_folders(data)
                    else: self.folder_map_request(data)
                except FileNotFoundError: self.json(404,{'error':'Folder or report not found.'})
                except RuntimeError as exc: self.json(409,{'error':str(exc)})
                return
            if self.path == '/api/serendipity':
                report_id=data.get('report_id')
                problem=data.get('problem','')
                action=data.get('action','build')
                if not isinstance(action,str) or action not in {'build','clear'}:
                    raise ValueError('Choose build or clear for the map.')
                if not isinstance(report_id,str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,120}',report_id):
                    raise ValueError('Choose a saved research report.')
                if not isinstance(problem,str) or len(problem)>2000:
                    raise ValueError('Describe the problem in at most 2,000 characters.')
                if self.access and not self.access.owns_report(report_id,self.owner):
                    self.json(404, {'error':'Report not found.'})
                    return
                try:
                    report=read_report(report_id)
                except (OSError,ValueError):
                    raise ValueError('Choose an available saved report.')
                if action=='build':
                    raise ValueError('Choose a research folder for Serendipity mapping. Add this report to a folder first.')
                if not BUSY.acquire(blocking=False):
                    self.json(409, {'error':'An exploration is already running. Try again when it finishes.'})
                    return
                if action=='clear':
                    try:
                        save_serendipity(report_id,report,None)
                        self.json(200, {'cleared':True,'report_id':report_id})
                    finally:
                        BUSY.release()
                    return
            if data.get('mode', 'research') != 'research':
                raise ValueError('Unsupported research mode.')
            topic = data.get("topic")
            search_intent = SearchIntent.model_validate(data['search_intent']).model_dump() if data.get('search_intent') is not None else None
            limit = data.get("max_results", 20)
            social = data.get("include_social", False)
            source_focus = data.get("source_focus", "all")
            if not isinstance(source_focus, str) or source_focus not in SOURCE_FOCI:
                raise ValueError("Choose all, primary, or secondary sources.")
            if not isinstance(topic, str) or not 1 <= len(topic.strip()) <= 4000:
                raise ValueError("Enter a question between 1 and 4,000 characters.")
            if type(limit) is not int or not 5 <= limit <= 50 or type(social) is not bool:
                raise ValueError("Choose 5–50 sources and a valid social-source setting.")
            refresh_map=data.get('refresh_map',True)
            if type(refresh_map) is not bool:
                raise ValueError('Choose whether to rebuild the map.')
            folder_id=data.get('folder_id')
            investigation=None
            if folder_id is not None:
                try: folder=self.checked_folder(folder_id)
                except FileNotFoundError:
                    self.json(404,{'error':'Folder not found.'});return
                if len(folder['report_ids'])>=30:
                    raise ValueError('This folder already has 30 reports. Choose a smaller folder before adding a query and refreshing its map.')
            if 'investigation_claim_id' in data:
                if not folder_id or data.get('parent_report_id'):
                    raise ValueError('Investigation searches must belong to a project and use ordinary research.')
                state=investigation_store().get_state(self.folder_owner,folder_id)
                claim=find_claim(state,data.get('investigation_claim_id'))
                direction=data.get('investigation_direction')
                if direction not in ('evidence','challenge','alternative','precedent','chronology','vocabulary'):
                    raise ValueError('Choose an investigation search direction.')
                investigation={'claim_id':claim['id'],'direction':direction}
            parent_id = data.get("parent_report_id")
            interests = data.get("interests")
            if interests is not None and (not isinstance(interests, str) or len(interests) > 240):
                raise ValueError("Keep your research interests under 240 characters.")
            memory, previous_sources = None, None
            if parent_id is not None:
                if not isinstance(parent_id, str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,120}", parent_id):
                    raise ValueError("Choose a saved report to continue researching.")
                if self.access and not self.access.owns_report(parent_id, self.owner):
                    self.json(404, {"error": "The parent report is unavailable."})
                    return
                try:
                    parent = read_report(parent_id)
                except (OSError, ValueError):
                    self.json(404, {"error": "The parent report is unavailable."})
                    return
                passage = validate_passage(parent, data['passage']) if 'passage' in data else None
                follow_id = data.get('follow_up_id')
                if follow_id is not None:
                    lead = next((lead for lead in parent.follow_ups if lead.id == follow_id), None)
                    if lead is None or passage:
                        raise ValueError("Choose a suggested direction from this report.")
                    topic = lead.question
                if passage:
                    topic = passage_question(passage)
                memory = branch_memory(parent_id, parent, interests, passage)
                previous_sources = parent.sources
            elif any(key in data for key in ('passage', 'follow_up_id')):
                raise ValueError("Choose a saved report before following a source.")
            elif interests:
                memory = ResearchMemory(root_topic=topic.strip(), interests=interests)
        except (ValueError, UnicodeDecodeError) as exc:
            self.json(400, {"error": str(exc)})
            return
        if not BUSY.acquire(blocking=False):
            self.json(409, {"error": "Another exploration is still running. Wait for it to finish."})
            return
        job_id = uuid.uuid4().hex
        try:
            if self.access:
                if self.access.history.recent_count(self.owner) >= 20:
                    BUSY.release()
                    self.json(429, {"error": "This key has reached 20 research runs in the past hour. Try again later."})
                    return
                self.access.history.start(job_id, self.owner, topic.strip(), source_focus)
        except Exception:
            BUSY.release()
            logging.exception("Could not record shared research")
            self.json(503, {"error": "Research history is unavailable. Please try again later."})
            return
        with LOCK:
            while len(JOBS) >= 20:
                JOBS.pop(next(iter(JOBS)))
            JOBS[job_id] = {"status": "running", "message": "Searching public sources", "completed": 0, "total": 0, "owner": self.owner}
        threading.Thread(target=run_research, args=(job_id, topic.strip(), limit, social, self.owner, self.access, source_focus, memory, previous_sources, search_intent, folder_id, refresh_map, investigation), daemon=True).start()
        self.json(202, {"job_id": job_id})


class BoundedHTTPServer(ThreadingHTTPServer):
    """Keep slow clients from creating unlimited handler threads."""
    daemon_threads = True
    # Windows SO_REUSEADDR can let two servers bind the same port, causing the
    # launcher to receive the other app's page. Fail cleanly instead.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(32)
        super().__init__(*args, **kwargs)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--shared", action="store_true", help="Require revocable recipient keys")
    parser.add_argument("--host", default="127.0.0.1", help="Use 0.0.0.0 only inside a private cloud container")
    parser.add_argument("--public-url", help="Exact HTTPS origin served by your reverse proxy")
    args = parser.parse_args()
    if args.host not in {"127.0.0.1", "localhost"} and not args.shared:
        parser.error("Non-loopback binding requires --shared")
    server = BoundedHTTPServer((args.host, args.port), Handler)
    from retire_legacy import archive_legacy
    archive_legacy(ARCHIVE.parent)
    if args.public_url:
        parsed = urlparse(args.public_url)
        if not args.shared or parsed.scheme != "https" or not parsed.netloc or parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.username:
            parser.error("--public-url must be an HTTPS origin and requires --shared")
        server.public_url = args.public_url.rstrip("/")
    if args.shared:
        try:
            server.access_store = AccessStore()
            server.access_store.history.recover()
        except FileNotFoundError:
            parser.error("Run python access_control.py init first, and save the owner key privately.")
    print(f"Allusion is ready: http://127.0.0.1:{args.port}", flush=True)
    adaptive_store().recover()
    graft_store().resume_interrupted()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
