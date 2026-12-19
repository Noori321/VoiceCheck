import torch
from torch import nn
import torchaudio


class SpectrogramCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = torchaudio.transforms.MelSpectrogram(
            sample_rate=16000, n_fft=512, hop_length=160, n_mels=64)
        layers = []
        channels = 1
        for width in (16, 32, 64):
            layers += [nn.Conv2d(channels, width, 3, padding=1),
                       nn.BatchNorm2d(width), nn.ReLU(), nn.MaxPool2d(2)]
            channels = width
        self.network = nn.Sequential(*layers, nn.AdaptiveAvgPool2d(1), nn.Flatten(),
                                     nn.Dropout(0.3), nn.Linear(64, 2))

    def forward(self, waveforms):
        mel = self.features(waveforms).clamp_min(1e-6).log()
        mel = (mel - mel.mean((1, 2), keepdim=True)) / mel.std((1, 2), keepdim=True).clamp_min(1e-5)
        return self.network(mel.unsqueeze(1))


class TransferModel(nn.Module):
    """Frozen pretrained Wav2Vec2 base with mean/std pooling and a trainable head."""
    def __init__(self, pretrained=False):
        super().__init__()
        self.backbone = (torchaudio.pipelines.WAV2VEC2_BASE.get_model() if pretrained
                         else torchaudio.models.wav2vec2_base())
        self.backbone.requires_grad_(False)
        self.head = nn.Sequential(nn.LayerNorm(1536), nn.Linear(1536, 128),
                                  nn.ReLU(), nn.Dropout(0.3), nn.Linear(128, 2))

    def train(self, mode=True):
        super().train(mode)
        self.backbone.eval()
        return self

    @torch.no_grad()
    def embed(self, waveforms):
        self.backbone.eval()
        hidden = self.backbone.extract_features(waveforms)[0][-1]
        return torch.cat([hidden.mean(1), hidden.std(1)], dim=1)

    def forward(self, waveforms):
        return self.head(self.embed(waveforms))


def build_model(name, pretrained=False):
    if name == 'cnn':
        return SpectrogramCNN()
    if name == 'transfer':
        return TransferModel(pretrained)
    raise ValueError(f'Unknown model: {name}')
