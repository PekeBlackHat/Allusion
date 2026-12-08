"""Opt-in public-web comparison. Writes evidence outside the user's library."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from allusion import AllusionAgent


def main():
    results = []
    cases = [('research','words','crusade'),
             ('research','subject','medieval Crusades film depictions'),
             ('news','words','crusade')]
    for mode, approach, focus in cases:
        print(f'CASE {mode}: {approach} / {focus}', flush=True)
        agent = AllusionAgent(delay_seconds=0,timeout=8)
        try:
            report = agent.explore('Crusades in the media',max_results=5,mode=mode,
                news_options={'window':'month'}, search_intent={'mode':approach,'focus':focus},
                progress=lambda message,*_: print(message,flush=True))
            results.append(report.model_dump())
            print(json.dumps({'mode':mode,'approach':approach,'queries':report.search_queries,
                'read':len(report.sources),'matches':sum(d.intent_match is True for d in report.sources),
                'stories':len(report.stories),'supported':sum(s.verification=='supported' for s in report.stories),
                'sources':[{'title':d.title,'url':d.url,'match':d.intent_match,'status':d.status} for d in report.sources],
                'cautions':report.cautions},ensure_ascii=True),flush=True)
        finally:
            agent.session.close()
        output = Path('.allusion/intent-live-check.json')
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(results,indent=2),encoding='utf-8')


if __name__ == '__main__':
    main()
