import unittest

import numpy as np

from tools.analyze_window_study import cluster_interval, matched_mask, metrics


class WindowAnalysisTests(unittest.TestCase):
    def test_balanced_error_accounts_for_class_imbalance(self):
        rows = [dict(label=0, center_score=.1)] * 9 + [dict(label=1, center_score=.1)]
        result = metrics(rows, 'center_score', np.ones(10, dtype=bool))
        self.assertEqual(result['accepted_accuracy'], .9)
        self.assertEqual(result['balanced_error'], .5)
        self.assertEqual(result['errors'], 1)

    def test_matched_selection_does_not_use_ground_truth(self):
        rows = [dict(id=str(i), label=i % 2, center_score=s) for i,s in enumerate([.01,.9,.9,.49])]
        chosen = matched_mask(rows, 'center_score', 2)
        relabeled = [dict(r, label=1-r['label']) for r in rows]
        np.testing.assert_equal(chosen, matched_mask(relabeled, 'center_score', 2))
        self.assertEqual(int(chosen.sum()), 2)
        self.assertTrue(chosen[0])
        self.assertFalse(chosen[3])

    def test_paired_identical_predictions_have_zero_difference_interval(self):
        rows = [dict(label=label, center_score=.8, mean_score=.8, speaker=str(speaker))
                for speaker in range(4) for label in [0,1]]
        result = cluster_interval(rows, 'speaker', iterations=200)
        self.assertEqual(result['mean_minus_center_balanced_error_95_percentile_interval'], [0.,0.])

    def test_one_class_duration_group_has_undefined_auc_and_missing_class_rate(self):
        rows = [dict(label=0, center_score=.1), dict(label=0, center_score=.9)]
        result = metrics(rows, 'center_score', [True, True])
        self.assertEqual(result['errors'], 1)
        self.assertIsNone(result['balanced_error'])
        self.assertIsNone(result['all_scores_roc_auc'])
        self.assertIsNone(result['automatic_false_real_per_all_fake'])
        self.assertIsNone(result['fake_review_rate'])


if __name__ == '__main__':
    unittest.main()
