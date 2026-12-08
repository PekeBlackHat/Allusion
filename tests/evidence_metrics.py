"""Selective-classification metrics. Abstention is distinct from neutral."""
import math
LABELS=('entailment','neutral','contradiction')
def divide(a,b):return a/b if b else None
def metrics(expected,predicted):
    if len(expected)!=len(predicted):raise ValueError('Prediction count differs from gold count.')
    matrix={g:{p:0 for p in (*LABELS,'abstain')} for g in LABELS}
    for g,p in zip(expected,predicted):matrix[g][p]+=1
    n=len(expected);decisions=sum(p!='abstain' for p in predicted);correct=sum(g==p for g,p in zip(expected,predicted))
    per_class={}
    for label in LABELS:
        tp=matrix[label][label];gold=sum(matrix[label].values());chosen=sum(matrix[g][label] for g in LABELS)
        per_class[label]=dict(precision=divide(tp,chosen),recall=divide(tp,gold),gold=gold,predicted=chosen)
    negatives=sum(g!='entailment' for g in expected);positives=n-negatives
    false_accept=sum(g!='entailment' and p=='entailment' for g,p in zip(expected,predicted))
    false_reject=sum(g=='entailment' and p in ('neutral','contradiction') for g,p in zip(expected,predicted))
    return dict(cases=n,decisions=decisions,coverage=divide(decisions,n),selective_accuracy=divide(correct,decisions),selective_risk=divide(decisions-correct,decisions),
        abstention_rate=divide(n-decisions,n),false_acceptance_rate=divide(false_accept,negatives),false_rejection_rate=divide(false_reject,positives),false_acceptances=false_accept,false_rejections=false_reject,
        support_abstentions=sum(g=='entailment' and p=='abstain' for g,p in zip(expected,predicted)),per_class=per_class,confusion=matrix,
        definitions='False acceptance = entailment prediction on non-entailment / gold non-entailment. False rejection = neutral or contradiction on gold entailment / gold entailment; abstentions reported separately. Undefined denominators are null.')
def temperature(scores,value=1):
    if value<=0:raise ValueError('Temperature must be positive.')
    logits={k:math.log(max(v,1e-12))/value for k,v in scores.items()};peak=max(logits.values());out={k:math.exp(v-peak) for k,v in logits.items()};total=sum(out.values())
    return {k:v/total for k,v in out.items()}
def calibration(expected,scores):
    if len(expected)!=len(scores):raise ValueError('Prediction count differs from gold count.')
    n=len(expected)
    if not n:return dict(nll=None,brier=None,ece=None,bins=[])
    bins=[];ece=0
    for i in range(10):
        chosen=[(g,s) for g,s in zip(expected,scores) if i/10<=max(s.values()) and (max(s.values())<(i+1)/10 or i==9)]
        if not chosen:continue
        confidence=sum(max(s.values()) for _,s in chosen)/len(chosen);accuracy=sum(max(s,key=s.get)==g for g,s in chosen)/len(chosen)
        ece+=len(chosen)/n*abs(confidence-accuracy);bins.append(dict(lower=i/10,count=len(chosen),confidence=confidence,accuracy=accuracy))
    return dict(nll=-sum(math.log(max(s[g],1e-12)) for g,s in zip(expected,scores))/n,
        brier=sum(sum((s[k]-(k==g))**2 for k in LABELS) for g,s in zip(expected,scores))/n,ece=ece,bins=bins)
def decide(scores,threshold=.85,margin=.5):
    ranked=sorted(scores,key=scores.get,reverse=True)
    return ranked[0] if scores[ranked[0]]>=threshold and scores[ranked[0]]-scores[ranked[1]]>=margin else 'abstain'
def risk_coverage(expected,scores):
    thresholds=sorted({max(s.values()) for s in scores},reverse=True);rows=[]
    for threshold in thresholds:
        predicted=[max(s,key=s.get) if max(s.values())>=threshold else 'abstain' for s in scores]
        m=metrics(expected,predicted);rows.append(dict(threshold=threshold,coverage=m['coverage'],risk=m['selective_risk'],decisions=m['decisions']))
    return rows
