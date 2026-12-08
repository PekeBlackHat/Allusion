import unittest
from evidence_decision import classify,aggregate
class EvidenceDecisionTests(unittest.TestCase):
    def test_neutral_and_abstention_are_distinct(self):
        neutral=classify(dict(scores=dict(entailment=.01,neutral=.98,contradiction=.01),truncated=False))
        self.assertEqual(neutral['label'],'neutral')
        uncertain=classify(dict(scores=dict(entailment=.5,neutral=.4,contradiction=.1),truncated=False))
        self.assertEqual(uncertain['label'],'abstain');self.assertIn('score_below_threshold',uncertain['reasons'])
    def test_invalid_or_truncated_outputs_abstain(self):
        for scores in [dict(entailment=float('nan'),neutral=0.,contradiction=0.),dict(entailment=2,neutral=-1,contradiction=0),dict(other=1)]:
            self.assertEqual(classify(dict(scores=scores))['label'],'abstain')
        self.assertEqual(classify(dict(scores=dict(entailment=.99,neutral=.005,contradiction=.005),truncated=True))['label'],'abstain')
    def test_quotation_and_scope_gates_are_separate_from_model_label(self):
        row=dict(decision=dict(label='entailment'),quotation=dict(verified=False))
        self.assertEqual(aggregate([row])['label'],'abstain');row['quotation']['verified']=True;row['context_blocked']=True
        self.assertEqual(aggregate([row])['label'],'abstain')
    def test_conflicting_evidence_never_verifies(self):
        rows=[dict(decision=dict(label=label),quotation=dict(verified=True)) for label in ['entailment','contradiction']]
        self.assertEqual(aggregate(rows)['status'],'mixed_evidence')
        row=aggregate(rows[:1]);self.assertEqual(row['status'],'provisional_support');self.assertEqual(row['verification_status'],'unverified')

    def test_partial_neutral_cannot_become_document_level_insufficiency(self):
        partial=dict(decision=dict(label='neutral'),quotation=dict(verified=True),complete_capture=False)
        self.assertEqual(aggregate([partial])['label'],'abstain')
        partial['complete_capture']=True
        self.assertEqual(aggregate([partial])['label'],'neutral')

    def test_fragment_support_cannot_override_uncertain_complete_capture(self):
        full=dict(decision=dict(label='abstain'),quotation=dict(verified=True),complete_capture=True)
        fragment=dict(decision=dict(label='entailment'),quotation=dict(verified=True),complete_capture=False)
        self.assertEqual(aggregate([full,fragment])['label'],'abstain')
