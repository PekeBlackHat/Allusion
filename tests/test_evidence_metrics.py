import unittest
from evidence_metrics import metrics,calibration,temperature,risk_coverage
class EvidenceMetricsTests(unittest.TestCase):
    def test_complete_abstention_has_undefined_selective_accuracy(self):
        m=metrics(['entailment','neutral'],['abstain','abstain'])
        self.assertEqual(m['coverage'],0);self.assertIsNone(m['selective_accuracy']);self.assertIsNone(m['selective_risk']);self.assertIsNone(m['per_class']['entailment']['precision'])
        self.assertEqual(m['per_class']['entailment']['recall'],0)
    def test_neutral_is_a_decision_and_abstention_is_not_rejection(self):
        m=metrics(['entailment','entailment','neutral','contradiction'],['neutral','abstain','entailment','contradiction'])
        self.assertEqual(m['coverage'],.75);self.assertEqual(m['selective_accuracy'],1/3)
        self.assertEqual(m['false_acceptance_rate'],.5);self.assertEqual(m['false_rejection_rate'],.5);self.assertEqual(m['support_abstentions'],1)
    def test_calibration_probability_metrics_and_empty_sets(self):
        s=dict(entailment=1.,neutral=0.,contradiction=0.)
        self.assertEqual(calibration(['entailment'],[s])['brier'],0);self.assertEqual(calibration(['entailment'],[s])['ece'],0)
        self.assertIsNone(calibration([],[])['nll']);self.assertAlmostEqual(sum(temperature(s,2).values()),1)
    def test_risk_coverage_keeps_equal_confidence_together(self):
        s=[dict(entailment=.9,neutral=.05,contradiction=.05)]*2
        curve=risk_coverage(['entailment','contradiction'],s)
        self.assertEqual(len(curve),1);self.assertEqual(curve[0]['coverage'],1);self.assertEqual(curve[0]['risk'],.5)
