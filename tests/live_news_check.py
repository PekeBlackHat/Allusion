"""Opt-in public-web audit; never saves reports into the user's library."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from allusion import AllusionAgent

if __name__=='__main__':
    rows=[]
    for topic in ['seaweed cattle methane','medieval manuscript discovery','sodium ion battery recycling']:
        agent=AllusionAgent(delay_seconds=0,timeout=8)
        try:
            report=agent.explore(topic,max_results=5,mode='news',news_options={'window':'month'})
            rows.append(report.model_dump())
            output=Path('.allusion/news-live-final.json');output.parent.mkdir(exist_ok=True)
            output.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps({'topic':topic,'sources':len(report.sources),'stories':len(report.stories),
                              'supported':sum(s.verification=='supported' for s in report.stories)}),flush=True)
        finally:
            agent.session.close()
