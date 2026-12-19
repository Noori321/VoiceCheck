import tempfile
import unittest
from pathlib import Path
import zipfile

from voice_detection.xmad import extract_archive, split_records


def example(speaker, official, label):
    pair = f'{speaker}/clip.wav'
    name = f'{speaker}/{label}/clip.wav'
    return dict(speaker=speaker, official_split=official, label=label,
                id=name, path=name, pair_id=pair)


class XMADPreparationTests(unittest.TestCase):
    def rows(self):
        rows = [example(f'train_{i}', 'train', label) for i in range(10) for label in (0, 1)]
        rows += [example('heldout_id', 'test_id', label) for label in (0, 1)]
        rows += [example('heldout_ood', 'test_ood', label) for label in (0, 1)]
        return rows

    def test_validation_uses_training_speakers_and_keeps_pairs(self):
        rows = self.rows()
        splits = split_records(rows, 0.2, 42)
        self.assertEqual(len(splits['train']), 16)
        self.assertEqual(len(splits['dev']), 4)
        self.assertEqual(splits['test_id'], [r for r in rows if r['official_split']=='test_id'])
        self.assertEqual(splits['test_ood'], [r for r in rows if r['official_split']=='test_ood'])
        self.assertEqual(splits, split_records(rows, 0.2, 42))
        for split in splits.values():
            for speaker in {r['speaker'] for r in split}:
                self.assertEqual({r['label'] for r in split if r['speaker']==speaker}, {0, 1})

    def test_rejects_official_speaker_leakage(self):
        rows = self.rows()
        rows[-1]['speaker'] = 'heldout_id'
        with self.assertRaisesRegex(ValueError, 'speaker overlap'):
            split_records(rows)

    def test_extract_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'bad.zip'
            with zipfile.ZipFile(archive, 'w') as zipped:
                zipped.writestr('../outside.txt', 'bad')
            with self.assertRaisesRegex(ValueError, 'Unsafe ZIP path'):
                extract_archive(archive, Path(directory)/'data', lambda **kw: None)
            self.assertFalse((Path(directory)/'outside.txt').exists())

    def test_extract_rejects_windows_case_collision(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'bad.zip'
            with zipfile.ZipFile(archive, 'w') as zipped:
                zipped.writestr('en/REAL.wav', 'a')
                zipped.writestr('en/real.wav', 'b')
            with self.assertRaisesRegex(ValueError, 'Duplicate Windows ZIP path'):
                extract_archive(archive, Path(directory)/'data', lambda **kw: None)


if __name__ == '__main__':
    unittest.main()
