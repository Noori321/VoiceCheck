from functools import lru_cache
from math import isfinite
from pathlib import Path
from threading import Lock
from time import perf_counter

import torch
from django.conf import settings

from voice_detection.audio import load_audio, load_audio_windows
from voice_detection.pipeline import load_checkpoint

INFERENCE_LOCK = Lock()
MODEL_NAMES = {'cnn': 'CNN baseline', 'transfer': 'Wav2Vec2 transfer learning'}


def describe_score(probability, smoke_model):
    """UI review guidance only. Research classification always uses threshold 0.5."""
    label = 'Fake' if probability >= 0.5 else 'Real'
    # A transparent display heuristic, not a calibrated uncertainty estimate.
    near_cutoff = 0.4 <= probability <= 0.6
    verdict = ('Demo only - no reliable verdict' if smoke_model else
               'Inconclusive - score near cutoff' if near_cutoff else f'Model predicts {label}')
    return dict(label=label, near_cutoff=near_cutoff, verdict=verdict)


def compare_results(results):
    if len(results) != 2:
        return None
    disagree = results[0]['label'] != results[1]['label']
    return dict(disagree=disagree, title='Models disagree' if disagree else 'Models agree',
                demo=any(r['smoke_model'] for r in results),
                inconclusive=any(r.get('needs_review', r['near_cutoff']) for r in results))


@lru_cache(maxsize=2)
def cached_model(path, modified):
    torch.set_num_threads(4)
    return load_checkpoint(path)


def summarize_windows(windows, scores, smoke_model):
    """Pilot review heuristic; raw classification always keeps threshold 0.5."""
    if not scores or any(not isfinite(s) or not 0 <= s <= 1 for s in scores):
        raise ValueError('The model returned an invalid score. Please check the checkpoint.')
    probability = sum(scores) / len(scores)
    spread = max(scores) - min(scores)
    reasons = []
    if len(scores) < 2:
        reasons.append('Fewer than two distinct audio windows: temporal stability cannot be assessed.')
    if any(w['issue'] for w in windows):
        reasons.append('At least one window is silent and could not be scored.')
    if min(scores) < 0.5 <= max(scores):
        reasons.append('The audio windows give different Real/Fake labels.')
    if spread > 0.2:
        reasons.append('The Fake scores differ by more than 20 percentage points.')
    description = describe_score(probability, smoke_model)
    if description['near_cutoff']:
        reasons.append('The combined score is in the 40-60% display review band.')
    if smoke_model:
        reasons.append('This checkpoint was trained on a demonstration subset.')
    if reasons and not smoke_model:
        description['verdict'] = 'Human review needed'
    return dict(**description, needs_review=bool(reasons), review_reasons=reasons,
                probability=probability, spread=spread)


def predict(source, model_name, analysis_mode='center'):
    if model_name not in {'cnn', 'transfer'}:
        raise ValueError('Choose a supported model.')
    if analysis_mode not in {'center', 'multi'}:
        raise ValueError('Choose a supported analysis method.')
    path = Path(settings.MODEL_DIR) / f'{model_name}.pt'
    if not path.is_file():
        raise FileNotFoundError(f'Train the {model_name} model first. See README step 4.')
    with INFERENCE_LOCK:
        model, metadata = cached_model(str(path), path.stat().st_mtime_ns)
        start = perf_counter()
        smoke_model = bool(metadata.get('limit', 0))
        details = {}
        with torch.inference_mode():
            if analysis_mode == 'multi':
                windows, waveforms, duration = load_audio_windows(source, metadata['seconds'])
                # Keep batch size one for the larger pretrained model.
                scores = [model(x.unsqueeze(0)).softmax(1)[0, 1].item() for x in waveforms]
                summary = summarize_windows(windows, scores, smoke_model)
                probability = summary.pop('probability')
                spread = summary.pop('spread')
                for window in windows:
                    if window['unique_index'] is not None:
                        score = scores[window['unique_index']]
                        window.update(fake_probability=round(score * 100, 2),
                                      label='Fake' if score >= 0.5 else 'Real')
                center = next(w for w in windows if w['position'] == 'center')
                details = dict(windows=windows, unique_windows=len(scores), duration=round(duration, 2),
                               spread_percentage_points=round(spread * 100, 2),
                               center_available=center['unique_index'] is not None,
                               center_fake_probability=center.get('fake_probability'),
                               center_label=center.get('label'))
            else:
                waveform = load_audio(source, metadata['seconds'], max_duration=60)
                probability = model(waveform.unsqueeze(0)).softmax(1)[0, 1].item()
                summary = describe_score(probability, smoke_model)
        return dict(**summary, **details, analysis_mode=analysis_mode,
                    fake_probability=round(probability * 100, 2),
                    real_probability=round((1 - probability) * 100, 2),
                    inference_ms=round((perf_counter() - start) * 1000, 1),
                    model=model_name, model_name=MODEL_NAMES[model_name], seconds=metadata['seconds'],
                    epoch=metadata.get('epoch'), training_samples=metadata.get('training_samples'),
                    subset_limit=metadata.get('limit', 0), smoke_model=smoke_model)
