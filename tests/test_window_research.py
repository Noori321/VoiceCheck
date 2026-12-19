import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from voice_detection.audio import load_audio
from voice_detection.window_research import edge_audio, review_mask, select_pairs, summarize


class WindowResearchTests(unittest.TestCase):
    def test_short_audio_has_no_artificial_view_diversity(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'short.wav'
            sf.write(path,np.sin(np.arange(16000)*.01)*.1,16000)
            center=load_audio(path,4)
            torch.testing.assert_close(center,edge_audio(path,4))
            torch.testing.assert_close(center,edge_audio(path,4,end=True))

    def test_long_audio_preserves_center_and_distinct_edges(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'long.wav'
            x=np.linspace(.01,.5,16000*6,dtype=np.float32)
            sf.write(path,x,16000,subtype='FLOAT')
            torch.testing.assert_close(load_audio(path,4),torch.from_numpy(x[16000:80000]))
            torch.testing.assert_close(edge_audio(path,4),torch.from_numpy(x[:64000]))
            torch.testing.assert_close(edge_audio(path,4,end=True),torch.from_numpy(x[-64000:]))

    def test_sampling_keeps_pairs_and_is_seeded(self):
        rows=[dict(pair_id=f'p{i}',label=str(label)) for i in range(8) for label in [0,1]]
        chosen=select_pairs(rows,3,42)
        self.assertEqual(chosen,select_pairs(rows,3,42))
        self.assertEqual(len(chosen),6)
        self.assertEqual(len({r['pair_id'] for r in chosen}),3)
        with self.assertRaises(ValueError):select_pairs(rows[:-1],3,42)

    def test_abstention_cannot_hide_empty_coverage(self):
        records=[dict(label=0,mean_score=.9,unique_views=1,votes_disagree=False,score_range=0),
                 dict(label=1,mean_score=.8,unique_views=3,votes_disagree=True,score_range=.7)]
        mask=review_mask(records,'stability',.2)
        result=summarize(records,[.9,.8],mask)
        self.assertEqual(result['coverage'],0)
        self.assertIsNone(result['accepted_error'])
        self.assertIsNone(result['false_fake_per_accepted_real'])
        self.assertEqual(result['real_review_rate'],1)
        self.assertEqual(result['fake_review_rate'],1)

if __name__=='__main__':unittest.main()
