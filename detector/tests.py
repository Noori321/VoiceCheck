import io
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

from voice_detection.audio import load_audio
from voice_detection.models import build_model
from voice_detection.pipeline import load_checkpoint
from .service import cached_model, compare_results, describe_score, predict, summarize_windows


class ResultExplanationTests(SimpleTestCase):
    def test_screenshot_scores_cross_cutoff_but_are_both_demo(self):
        cnn = describe_score(0.4928, True)
        transfer = describe_score(0.5626, True)
        self.assertEqual(cnn['label'], 'Real')
        self.assertEqual(transfer['label'], 'Fake')
        for result in (cnn, transfer):
            self.assertTrue(result['near_cutoff'])
            self.assertEqual(result['verdict'], 'Demo only - no reliable verdict')

    def test_full_checkpoint_boundary_and_review_band(self):
        self.assertEqual(describe_score(0.5, False)['label'], 'Fake')
        self.assertIn('Inconclusive', describe_score(0.5626, False)['verdict'])
        self.assertEqual(describe_score(0.9, False)['verdict'], 'Model predicts Fake')
        self.assertEqual(describe_score(0.1, False)['verdict'], 'Model predicts Real')


def wav_bytes(rate=8000, seconds=0.5, silent=False):
    x = np.zeros(round(rate * seconds)) if silent else 0.1 * np.sin(
        2 * np.pi * 220 * np.arange(round(rate * seconds)) / rate)
    stream = io.BytesIO()
    sf.write(stream, x, rate, format='WAV')
    return stream.getvalue()


class AudioTests(SimpleTestCase):
    def test_resample_repeat_and_mono(self):
        waveform = load_audio(io.BytesIO(wav_bytes()), seconds=1)
        self.assertEqual(waveform.shape, (16000,))
        self.assertTrue(torch.isfinite(waveform).all())

    def test_reject_silence(self):
        with self.assertRaisesRegex(ValueError, 'silent'):
            load_audio(io.BytesIO(wav_bytes(silent=True)))

    def test_reject_duration(self):
        with self.assertRaisesRegex(ValueError, 'at most'):
            load_audio(io.BytesIO(wav_bytes(seconds=2)), max_duration=1)

    def test_checkpoint_roundtrip(self):
        torch.set_num_threads(2)
        model = build_model('cnn').eval()
        x = torch.randn(1, 16000)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'cnn.pt'
            torch.save(dict(model='cnn', state_dict=model.state_dict(), seconds=1., limit=2), path)
            restored, _ = load_checkpoint(path)
            with torch.inference_mode():
                torch.testing.assert_close(model(x), restored(x))


class UploadTests(SimpleTestCase):
    def test_get(self):
        response = self.client.get('/')
        self.assertContains(response, 'Analyze a recording')
        self.assertContains(response, 'Compare both models')
        self.assertContains(response, 'Wav2Vec2 - primary research model')
        self.assertContains(response, '<option value="transfer" selected>')
        self.assertContains(response, '<option value="multi" selected>')

    def test_empty_post_is_bound(self):
        self.assertContains(self.client.post('/', {}), 'This field is required.')

    def test_compare_rewinds_identical_upload_and_explains_disagreement(self):
        from unittest.mock import patch
        content = wav_bytes()
        observed = []

        def fake_predict(source, name):
            observed.append((name, source.read()))
            probability = 0.4928 if name == 'cnn' else 0.5626
            return dict(**describe_score(probability, True), model=name, model_name=name,
                        smoke_model=True, subset_limit=16, fake_probability=probability * 100,
                        real_probability=(1-probability) * 100, seconds=4, inference_ms=1)

        with patch('detector.views.predict', side_effect=fake_predict):
            response = self.client.post('/', {'model': 'both', 'audio': SimpleUploadedFile('same.wav', content)})
        self.assertEqual(observed, [('cnn', content), ('transfer', content)])
        self.assertContains(response, 'Models disagree')
        self.assertContains(response, 'Demo only - no reliable verdict', count=2)
        self.assertContains(response, 'same.wav')

    def test_agreement_is_not_ground_truth(self):
        rows = [dict(label='Fake', smoke_model=False, near_cutoff=False) for _ in range(2)]
        self.assertFalse(compare_results(rows)['disagree'])
        self.assertIsNone(compare_results(rows[:1]))

    def test_missing_audio(self):
        response = self.client.post('/', {'model': 'cnn'})
        self.assertContains(response, 'This field is required.')

    def test_invalid_extension(self):
        response = self.client.post('/', {'model': 'cnn', 'audio': SimpleUploadedFile('bad.txt', b'bad')})
        self.assertContains(response, 'Upload a WAV, FLAC, or OGG')

    def test_unknown_model(self):
        response = self.client.post('/', {'model': '../escape', 'audio': SimpleUploadedFile('a.wav', wav_bytes())})
        self.assertContains(response, 'Select a valid choice')

    def test_unknown_analysis_method(self):
        response = self.client.post('/', {'model': 'transfer', 'analysis_mode': '../other',
            'audio': SimpleUploadedFile('a.wav', wav_bytes())})
        self.assertContains(response, 'Select a valid choice')

    def test_missing_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_DIR=Path(directory)):
            response = self.client.post('/', {'model': 'cnn', 'audio': SimpleUploadedFile('a.wav', wav_bytes())})
        self.assertContains(response, 'Train the cnn model first')

    def test_actual_upload_prediction_and_corrupt_audio(self):
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_DIR=Path(directory)):
            torch.save(dict(model='cnn', state_dict=build_model('cnn').state_dict(), seconds=1., limit=2),
                       Path(directory) / 'cnn.pt')
            response = self.client.post('/', {'model': 'cnn', 'audio': SimpleUploadedFile('a.wav', wav_bytes())})
            self.assertContains(response, 'Fake model score')
            self.assertContains(response, 'small test subset')
            response = self.client.post('/', {'model': 'cnn', 'audio': SimpleUploadedFile('a.wav', b'corrupt')})
            self.assertContains(response, 'Unable to process this recording')
            cached_model.cache_clear()

    def test_csrf_enforced(self):
        from django.test import Client
        response = Client(enforce_csrf_checks=True).post('/', {'model': 'cnn'})
        self.assertEqual(response.status_code, 403)


class MultiWindowTests(SimpleTestCase):
    class ScoresModel(torch.nn.Module):
        def __init__(self, scores):
            super().__init__()
            self.scores = iter(scores)
            self.calls = 0

        def forward(self, waveform):
            self.calls += 1
            score = next(self.scores)
            return torch.tensor([[1-score, score]]).log()

    def recording(self, silent_center=False):
        # Three distinct one-second windows, without relying on speech synthesis.
        x = np.concatenate([np.full(16000, .1), np.full(16000, 0 if silent_center else .2),
                            np.full(16000, .3)])
        stream = io.BytesIO()
        sf.write(stream, x, 16000, format='WAV', subtype='FLOAT')
        return stream.getvalue()

    def invoke(self, content, scores, post=False):
        from unittest.mock import patch
        model = self.ScoresModel(scores)
        with tempfile.TemporaryDirectory() as directory, override_settings(MODEL_DIR=Path(directory)):
            (Path(directory) / 'transfer.pt').touch()
            with patch('detector.service.cached_model', return_value=(model, dict(seconds=1., limit=0))):
                audio = SimpleUploadedFile('three.wav', content)
                if post:
                    result = self.client.post('/', dict(model='transfer', analysis_mode='multi', audio=audio))
                else:
                    result = predict(audio, 'transfer', analysis_mode='multi')
        return model, result

    def test_distinct_views_mean_and_center_baseline(self):
        model, result = self.invoke(self.recording(), [.1, .15, .2])
        self.assertEqual(model.calls, 3)
        self.assertEqual(result['unique_windows'], 3)
        self.assertAlmostEqual(result['fake_probability'], 15, places=2)
        self.assertEqual(result['center_label'], 'Real')
        self.assertFalse(result['needs_review'])
        self.assertEqual([w['start_seconds'] for w in result['windows']], [0, 1, 2])

    def test_short_file_runs_model_once_and_requires_review(self):
        model, result = self.invoke(wav_bytes(seconds=.5), [.9])
        self.assertEqual(model.calls, 1)
        self.assertEqual(result['unique_windows'], 1)
        self.assertTrue(result['needs_review'])
        self.assertEqual(result['verdict'], 'Human review needed')
        self.assertEqual([w['duplicate_of'] for w in result['windows']], [None, 'Start', 'Start'])

    def test_silent_center_does_not_become_a_fake_score(self):
        model, result = self.invoke(self.recording(silent_center=True), [.1, .2])
        self.assertEqual(model.calls, 2)
        self.assertFalse(result['center_available'])
        self.assertIsNone(result['center_fake_probability'])
        self.assertTrue(result['needs_review'])
        self.assertIn('silent', ' '.join(result['review_reasons']))

    def test_disagreement_and_wide_range_require_review(self):
        _, result = self.invoke(self.recording(), [.1, .9, .8])
        self.assertTrue(result['needs_review'])
        self.assertIn('different Real/Fake', ' '.join(result['review_reasons']))
        self.assertIn('20 percentage points', ' '.join(result['review_reasons']))

    def test_html_shows_windows_baseline_and_experimental_limits(self):
        _, response = self.invoke(self.recording(), [.1, .9, .8], post=True)
        self.assertContains(response, 'Human review needed')
        self.assertContains(response, 'Scores for each sampled window')
        self.assertContains(response, 'Center-only baseline on this upload')
        self.assertContains(response, 'Combined raw label: Fake')
        self.assertContains(response, 'not been validated')

    def test_compare_both_rewinds_upload_in_multi_mode(self):
        from unittest.mock import patch
        observed = []
        def fake_predict(source, name, analysis_mode):
            observed.append((name, analysis_mode, source.read()))
            return dict(**describe_score(.2, False), model=name, model_name=name,
                        fake_probability=20, real_probability=80, inference_ms=1, seconds=4,
                        smoke_model=False, analysis_mode='center')
        content = self.recording()
        with patch('detector.views.predict', side_effect=fake_predict):
            response = self.client.post('/', dict(model='both', analysis_mode='multi',
                audio=SimpleUploadedFile('same.wav', content)))
        self.assertEqual(observed, [('cnn', 'multi', content), ('transfer', 'multi', content)])
        self.assertContains(response, 'Models agree')

    def test_invalid_scores_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'invalid score'):
            summarize_windows([], [float('nan')], False)

    def test_duration_limit_still_applies_in_multi_mode(self):
        from voice_detection.audio import load_audio_windows
        with self.assertRaisesRegex(ValueError, 'at most'):
            load_audio_windows(io.BytesIO(wav_bytes(seconds=2)), seconds=1, max_duration=1)

    def test_review_propagates_into_two_model_summary(self):
        results = [dict(label='Real', smoke_model=False, near_cutoff=False, needs_review=True),
                   dict(label='Real', smoke_model=False, near_cutoff=False, needs_review=False)]
        self.assertTrue(compare_results(results)['inconclusive'])
