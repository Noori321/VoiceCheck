from math import gcd

import numpy as np
import soundfile as sf
import torch
from scipy.signal import resample_poly

SAMPLE_RATE = 16000


class SilentAudioError(ValueError):
    """The selected window contains no measurable audio."""


def load_audio(source, seconds=4.0, max_duration=None, position='center'):
    """Decode a bounded start/center/end window and resample/repeat it.

    Center remains the default used by the original training and evaluation.
    File-like uploads are rewound because SoundFile advances their cursor.
    """
    if position not in {'start', 'center', 'end'}:
        raise ValueError('Choose a start, center or end audio window.')
    if hasattr(source, 'seek'):
        source.seek(0)
    with sf.SoundFile(source) as stream:
        duration = len(stream) / stream.samplerate
        if duration < 0.1:
            raise ValueError('Please upload at least 0.1 seconds of speech.')
        if max_duration and duration > max_duration:
            raise ValueError(f'Recording must be at most {max_duration} seconds.')
        # Read only one window, bounding decoded memory even for long files.
        frames = min(len(stream), round(seconds * stream.samplerate))
        offset = {'start': 0, 'center': (len(stream) - frames) // 2,
                  'end': len(stream) - frames}[position]
        stream.seek(max(0, offset))
        audio = stream.read(frames, dtype='float32', always_2d=True).mean(axis=1)
        rate = stream.samplerate
    if not np.isfinite(audio).all():
        raise ValueError('Audio contains invalid samples.')
    if np.max(np.abs(audio)) < 1e-7:
        raise SilentAudioError('The recording is silent. Please upload speech.')
    if rate != SAMPLE_RATE:
        divisor = gcd(rate, SAMPLE_RATE)
        audio = resample_poly(audio, SAMPLE_RATE // divisor, rate // divisor)
    target = round(seconds * SAMPLE_RATE)
    audio = np.tile(audio, int(np.ceil(target / len(audio))))[:target]
    return torch.from_numpy(np.ascontiguousarray(audio, dtype=np.float32))


def load_audio_windows(source, seconds=4.0, max_duration=60):
    """Return three crop descriptions and distinct valid waveform inputs.

    Silent crops remain visible as unavailable. Duplicate waveforms share one
    input index, so repeated/overlapping positions do not become extra votes.
    No speech-activity detection or independence of overlapping crops is claimed.
    """
    if hasattr(source, 'seek'):
        source.seek(0)
    with sf.SoundFile(source) as stream:
        duration = len(stream) / stream.samplerate
        rate = stream.samplerate
        frames = min(len(stream), round(seconds * rate))
        total_frames = len(stream)
    if duration < 0.1:
        raise ValueError('Please upload at least 0.1 seconds of speech.')
    if max_duration and duration > max_duration:
        raise ValueError(f'Recording must be at most {max_duration} seconds.')
    windows, unique = [], []
    for position in ('start', 'center', 'end'):
        offset = {'start': 0, 'center': (total_frames - frames) // 2,
                  'end': total_frames - frames}[position]
        window = dict(position=position, title=position.capitalize(),
                      start_seconds=max(0, offset) / rate,
                      end_seconds=(max(0, offset) + frames) / rate,
                      unique_index=None, duplicate_of=None, issue=None)
        try:
            waveform = load_audio(source, seconds, max_duration, position)
        except SilentAudioError:
            window['issue'] = 'Silent window - no score'
        else:
            match = next((i for i, value in enumerate(unique) if torch.equal(value, waveform)), None)
            if match is None:
                match = len(unique)
                unique.append(waveform)
            else:
                window['duplicate_of'] = next(w['title'] for w in windows if w['unique_index'] == match)
            window['unique_index'] = match
        windows.append(window)
    if not unique:
        raise SilentAudioError('The recording is silent. Please upload speech.')
    return windows, unique, duration
