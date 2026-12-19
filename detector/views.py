import logging
from pathlib import Path
import soundfile as sf
from django.conf import settings
from django.shortcuts import render
from .forms import AudioUploadForm
from .service import MODEL_NAMES, compare_results, predict

logger = logging.getLogger(__name__)


def index(request):
    form = AudioUploadForm(request.POST if request.method == 'POST' else None,
                           request.FILES if request.method == 'POST' else None)
    results, error, filename = [], None, None
    if request.method == 'POST' and form.is_valid():
        try:
            audio = form.cleaned_data['audio']
            filename = audio.name
            names = ['cnn', 'transfer'] if form.cleaned_data['model'] == 'both' else [form.cleaned_data['model']]
            for name in names:
                audio.seek(0)
                if form.cleaned_data['analysis_mode'] == 'multi':
                    results.append(predict(audio, name, analysis_mode='multi'))
                else:
                    results.append(predict(audio, name))
        except (FileNotFoundError, ValueError) as exc:
            error = str(exc)
        except sf.LibsndfileError:
            error = 'Unable to process this recording. Upload a valid WAV, FLAC, or OGG audio file.'
        except (RuntimeError, OSError, EOFError):
            logger.exception('Audio prediction failed')
            error = 'Unable to process this recording. Check the audio file and model checkpoint.'
    models = [dict(name=label, ready=(Path(settings.MODEL_DIR) / f'{name}.pt').is_file())
              for name, label in MODEL_NAMES.items()]
    return render(request, 'detector/index.html', dict(form=form, results=results, error=error,
                  filename=filename, comparison=compare_results(results), models=models))
