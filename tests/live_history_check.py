"""Opt-in live search audit. Never runs as part of the offline unit suite.

Usage: python tests/live_history_check.py --output .allusion/history-before.json
Public web queries only; no report is saved to the user's research archive.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from allusion import AllusionAgent
from historical_sources import query_discipline

QUESTIONS = ['French Revolution causes', 'Industrial Revolution working conditions',
             'daily life in ancient Egypt', 'Haitian Revolution',
             'women during World War I', 'Mughal Empire religious policy']


def run(question, focus):
    agent = AllusionAgent(delay_seconds=0, timeout=7)
    start = time.monotonic()
    try:
        report = agent.explore(question, max_results=3, source_focus=focus)
        data = report.model_dump()
        data['elapsed_seconds'] = round(time.monotonic()-start, 1)
        data['discipline'] = query_discipline(question)
        return data
    finally:
        agent.session.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--questions', type=int, default=6)
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(run, q, f):(q,f) for q in QUESTIONS[:args.questions] for f in ('primary','secondary')}
        for job in as_completed(jobs):
            q,f=jobs[job]
            try:
                report=job.result()
                rows.append(report)
                counts={k:sum(d['historical_source_type']==k for d in report['sources']) for k in ('primary','secondary','mixed','unclassified')}
                print(json.dumps({'question':q,'focus':f,'discipline':report['discipline'],'seconds':report['elapsed_seconds'],'counts':counts,'audit':report['search_audit']}),flush=True)
            except Exception as exc:
                rows.append({'topic':q,'source_focus':f,'error':str(exc)})
                print(f'ERROR {q} / {f}: {exc}',flush=True)
            output.write_text(json.dumps(rows, ensure_ascii=False, indent=2),encoding='utf-8')
