import csv
import json
import random
from collections import Counter
from pathlib import Path

from torch.utils.data import Dataset

from .audio import load_audio


def prepare(root, output):
    root, output = Path(root).resolve(), Path(output)
    output.mkdir(parents=True, exist_ok=True)
    summary = {}
    for split, suffix in [('train', 'trn'), ('dev', 'trl'), ('eval', 'trl')]:
        protocol = root / 'ASVspoof2019_LA_cm_protocols' / f'ASVspoof2019.LA.cm.{split}.{suffix}.txt'
        rows = []
        for line in protocol.read_text().splitlines():
            speaker, uid, _, attack, label = line.split()
            if label not in ('bonafide', 'spoof'):
                raise ValueError(f'Unknown label: {label}')
            path = root / f'ASVspoof2019_LA_{split}' / 'flac' / f'{uid}.flac'
            if not path.is_file():
                raise FileNotFoundError(path)
            rows.append(dict(path=str(path), id=uid, speaker=speaker, attack=attack,
                             label=int(label == 'spoof')))
        with (output / f'{split}.csv').open('w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        summary[split] = dict(Counter('fake' if r['label'] else 'real' for r in rows))
    (output / 'summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


def read_rows(manifest, limit=0, seed=42):
    with Path(manifest).open(newline='', encoding='utf-8') as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row['label'] = int(row['label'])
    if limit:
        if limit < 2:
            raise ValueError('Subset size must be at least 2.')
        # Balanced smoke subsets; full runs preserve the official distribution.
        rng = random.Random(seed)
        groups = [[r for r in rows if r['label'] == label] for label in (0, 1)]
        for group in groups:
            rng.shuffle(group)
        rows = groups[0][:limit // 2] + groups[1][:limit - limit // 2]
        rng.shuffle(rows)
    return rows


class AudioDataset(Dataset):
    def __init__(self, rows, seconds):
        self.rows, self.seconds = rows, seconds

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        return load_audio(row['path'], self.seconds), row['label']
