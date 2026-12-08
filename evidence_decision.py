"""Inspectable provisional decisions; evidence validity is not model confidence."""
import math

LABELS=('entailment','neutral','contradiction')
MINIMUM_SCORE=.85
MINIMUM_MARGIN=.5
TEMPERATURE=2.7  # Fitted once by calibration-set NLL; no held-out tuning.
CALIBRATION_ID='pilot004-temperature-f57c6fa2a243faa0'

def scaled_scores(scores):
    logits={k:math.log(max(v,1e-12))/TEMPERATURE for k,v in scores.items()};peak=max(logits.values())
    values={k:math.exp(v-peak) for k,v in logits.items()};total=sum(values.values())
    return {k:v/total for k,v in values.items()}

def validate_prediction(value):
    if not isinstance(value,dict) or not isinstance(value.get('scores'),dict):raise ValueError('Missing classifier scores.')
    scores=value['scores']
    if set(scores)!=set(LABELS) or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in scores.values()):raise ValueError('Invalid classifier scores.')
    if abs(sum(scores.values())-1)>1e-4:raise ValueError('Classifier scores are not normalized.')
    if type(value.get('truncated',False)) is not bool:raise ValueError('Invalid truncation flag.')
    return value

def classify(value):
    """Neutral is a semantic decision; abstention is failure to decide."""
    try:validate_prediction(value)
    except ValueError as exc:return dict(label='abstain',reasons=['invalid_model_output'],detail=str(exc))
    scores=value['scores'];ranked=sorted(scores,key=scores.get,reverse=True);top=ranked[0];margin=scores[top]-scores[ranked[1]]
    reasons=[]
    if value.get('truncated'):reasons.append('token_truncation')
    if scores[top]<MINIMUM_SCORE:reasons.append('score_below_threshold')
    if margin<MINIMUM_MARGIN:reasons.append('margin_below_threshold')
    return dict(label='abstain' if reasons else top,top_label=top,model_score=scores[top],margin=margin,reasons=reasons,
                score_interpretation='Model class confidence; calibration details are separate. Not probability of historical or scientific truth.')

def aggregate(windows):
    eligible=[w for w in windows if w['decision']['label']!='abstain' and w['quotation']['verified'] and not w.get('context_blocked')]
    labels={w['decision']['label'] for w in eligible}
    if 'entailment' in labels and 'contradiction' in labels:return dict(label='abstain',status='mixed_evidence',reasons=['conflicting_captured_passages'])
    complete=[w for w in windows if w.get('complete_capture') and not w.get('truncated')]
    if complete:
        # An isolated sentence must not override the meaning of a complete,
        # available capture. Its neutral verdict describes that sentence only.
        eligible=[w for w in eligible if w.get('complete_capture')]
        labels={w['decision']['label'] for w in eligible}
    else:
        eligible=[w for w in eligible if w['decision']['label']!='neutral']
        labels={w['decision']['label'] for w in eligible}
    label='entailment' if 'entailment' in labels else 'contradiction' if 'contradiction' in labels else 'neutral' if 'neutral' in labels else 'abstain'
    status={'entailment':'provisional_support','contradiction':'provisional_contradiction','neutral':'insufficient_evidence','abstain':'insufficient_evidence'}[label]
    return dict(label=label,status=status,reasons=[] if label!='abstain' else ['no_eligible_passage'],basis='complete_capture' if complete else 'retrieved_passage',
        verification_status='unverified',human_review_status='not_reviewed')
