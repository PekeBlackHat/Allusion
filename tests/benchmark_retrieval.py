"""Authored relevance fixtures; not an independently adjudicated accuracy claim."""
from collections import Counter
import json
import math
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from investigation import tokens
from research_retrieval import lexical_rows, fuse, words, identifiers

CASES=[
 ('history','MS M.81 elephant',[],[
  ('other','MS M.82','The manuscript depicts an elephant in a medieval bestiary.'),
  ('correct','MS M.81','The elephant appears on this folio.')]),
 ('biology','yeast fermentation temperature',[],[
  ('other','General food research','A collection of yeast fermentation temperature articles. '+('General unrelated collection descriptions. '*50)),
  ('correct','Controlled yeast experiment','Yeast fermentation temperature was controlled in the experimental conditions. Growth varied with the treatment.')]),
 ('neuroscience','hippocampal theta oscillations',[],[
  ('other','Visual attention','Neural oscillations accompany visual attention.'),
  ('correct','Hippocampal theta','Hippocampal theta oscillations varied during spatial memory retrieval.')]),
 ('engineering','hydraulic pressure loss',[],[
  ('other','Urban pressure','Urban housing pressure and financial loss were measured.'),
  ('correct','Channel experiment','Hydraulic pressure loss depends on viscosity and channel geometry.')]),
 ('computer science','RFC 9000 transport specification',[],[
  ('other','RFC 9999','A transport specification summary of transport specification protocols.'),
  ('correct','RFC 9000','QUIC: a UDP-based multiplexed and secure transport.')]),
 ('multilingual','membrane permeability',[['permeability','perméabilité']], [
  ('other','Membrane art','Membrane is the title of a public art exhibition.'),
  ('correct','Perméabilité membranaire','La perméabilité des membranes dépend du milieu et des gradients de concentration.')]),
 ('unseen domain','madder textile dye mordant',[],[
  ('other','Textile collections','A catalogue of textile manufacturing tools.'),
  ('correct','Madder dye experiments','Madder textile dye changes with the mordant and fibre preparation.')]),
]

EXTENDED_CASES=[
 ('French ecology','diversité habitats',[],[
  ('other','Habitats','Une exposition artistique sur les habitats.'),
  ('correct','Écologie','La diversite des habitats explique la distribution des espèces observées.')]),
 ('French metallurgy','corrosion métaux',[],[
  ('other','Corrosion','Une sculpture intitulée Corrosion représente une ville abandonnée.'),
  ('correct','Essai métallurgique','La corrosion des metaux dépend du pH et de la durée du traitement.')]),
 ('Spanish agriculture','acido suelos',[],[
  ('other','Suelos','Los suelos son el tema de una exposición de diseño.'),
  ('correct','Química agrícola','Los ácidos de los suelos modifican la disponibilidad de nutrientes.')]),
 ('Portuguese microbiology','bacterias fermentacao',[],[
  ('other','Bactérias','Catálogo de imagens artísticas inspiradas em bactérias.'),
  ('correct','Ensaio','As bactérias participam da fermentação durante o experimento controlado.')]),
 ('English ecology plurals','wetland nutrient',[],[
  ('other','Wetland paintings','Wetland is a landscape painting collection.'),
  ('correct','Environmental survey','Wetlands retain nutrients through vegetation and sediment processes.')]),
 ('English computing plurals','packet checksum',[],[
  ('other','Packet packaging','Packet packaging designs for retail display.'),
  ('correct','Network experiment','Packets with invalid checksums were discarded during transmission.')]),
 ('German exact orthography','Wärmeleitung Kristall',[],[
  ('other','Kristall artwork','Kristall is a gallery exhibition about light.'),
  ('correct','Experiment','Wärmeleitung im Kristall wurde bei verschiedenen Temperaturen gemessen.')]),
 ('Japanese exact terms','発酵 温度',[],[
  ('other','展示','温度 展示 美術'),
  ('correct','実験','発酵 温度 実験 測定')]),
]


def baseline(records,query,aliases):
    q=tokens(query)
    for group in aliases:
        if any(tokens(t)<=q for t in group):q.update(tokens(' '.join(group)))
    q-=tokens('a an the and or in on of to for with is are was were by from that this how what does did evidence sources')
    sets=[tokens(r['title']+' '+r['excerpt']) for r in records]
    weights={t:math.log(1+len(records)/(1+sum(t in x for x in sets))) for t in q}
    return sorted(range(len(records)),key=lambda i:sum(weights[t] for t in q&sets[i])/max(1,sum(weights.values())),reverse=True)


def prior_bm25(records,query,aliases):
    wanted=set(words(query));original=set(wanted)
    for group in aliases:
        if any(set(words(t)) and set(words(t))<=original for t in group):wanted.update(words(' '.join(group)))
    counts=[Counter(words(r['title']+' '+r['excerpt'])) for r in records]
    sizes=[sum(c.values()) for c in counts];avg=sum(sizes)/max(1,len(sizes))
    idf={t:math.log(1+(len(records)-sum(t in c for c in counts)+.5)/(sum(t in c for c in counts)+.5)) for t in wanted}
    ids=identifiers(query);rows=[]
    for r,c,size in zip(records,counts,sizes):
        score=sum(idf[t]*c[t]*2.2/(c[t]+1.2*(.25+.75*size/max(1,avg))) for t in wanted if c[t])
        rows.append(dict(record=r,lexical=score,semantic=None,identifier_match=bool(ids and ids<=identifiers(r['title']+' '+r['url']+' '+r['excerpt']))))
    return fuse(rows)


def evaluate(cases=CASES):
    rows=[];started=time.perf_counter()
    for domain,query,aliases,items in cases:
        records=[dict(id=key,title=title,excerpt=text,url='https://example.org/'+key) for key,title,text in items]
        old=[records[i]['id'] for i in baseline(records,query,aliases)]
        prior=[r['record']['id'] for r in prior_bm25(records,query,aliases)]
        new=[r['record']['id'] for r in fuse(lexical_rows(records,query,aliases))]
        def rank(ranking):return ranking.index('correct')+1 if 'correct' in ranking else None
        rows.append(dict(domain=domain,baseline_rank=rank(old),prior_bm25_rank=rank(prior),new_rank=rank(new)))
    def metric(key):
        return dict(precision_at_1=sum(r[key]==1 for r in rows)/len(rows),recall_at_3=sum(r[key] is not None and r[key]<=3 for r in rows)/len(rows),mrr=sum(1/r[key] if r[key] else 0 for r in rows)/len(rows),top1_correct=sum(r[key]==1 for r in rows),total=len(rows))
    return dict(fixture=f'{len(cases)} authored cases; no independent human adjudication or live-provider coverage measurement',baseline=metric('baseline_rank'),prior_bm25=metric('prior_bm25_rank'),bm25_identifiers_rrf=metric('new_rank'),cases=rows,seconds=round(time.perf_counter()-started,5))


if __name__=='__main__':
    result={'original':evaluate(),'expanded':evaluate(CASES+EXTENDED_CASES)}
    print(json.dumps(result,indent=2))
    output=Path(__file__).resolve().parents[1]/'.allusion/adaptive-retrieval-benchmark.json'
    output.parent.mkdir(exist_ok=True);output.write_text(json.dumps(result,indent=2),encoding='utf-8')
