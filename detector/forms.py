from pathlib import Path
from django import forms


class AudioUploadForm(forms.Form):
    model = forms.ChoiceField(initial='transfer', choices=[
        ('transfer', 'Wav2Vec2 - primary research model'),
        ('cnn', 'CNN baseline'), ('both', 'Compare both models')])
    analysis_mode = forms.ChoiceField(label='Analysis method', initial='multi', required=False,
        choices=[('multi', 'Start, center and end - research method'),
                 ('center', 'Center window only - baseline')])
    audio = forms.FileField(label='Speech recording', widget=forms.ClearableFileInput(
        attrs={'accept': '.wav,.flac,.ogg'}))

    def clean_analysis_mode(self):
        # Older clients posting only model/audio retain the original behavior.
        return self.cleaned_data.get('analysis_mode') or 'center'

    def clean_audio(self):
        audio = self.cleaned_data['audio']
        if Path(audio.name).suffix.lower() not in {'.wav', '.flac', '.ogg'}:
            raise forms.ValidationError('Upload a WAV, FLAC, or OGG recording.')
        if audio.size > 10 * 1024 * 1024:
            raise forms.ValidationError('Maximum file size is 10 MB.')
        return audio
