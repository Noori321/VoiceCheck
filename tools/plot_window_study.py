"""Export transparent development-study comparison figures (PNG and SVG)."""
import argparse
import json
import os
from pathlib import Path

os.environ.setdefault('MPLCONFIGDIR', str(Path('tmp/matplotlib').resolve()))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main(base):
    report = json.loads((base/'analysis.json').read_text())
    external = report.get('scope') == 'external'
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5), layout='constrained')
    positions = np.arange(2)
    width = .34
    for offset, key, title, color in [(-.5, 'center', 'Center only', '#526b86'),
                                      (.5, 'mean', 'Unique-window mean', '#137d75')]:
        values = [100*report['models'][m][key]['accepted_accuracy'] for m in ['transfer', 'cnn']]
        bars = axes[0].bar(positions+offset*width, values, width, label=title, color=color)
        axes[0].bar_label(bars, fmt='%.2f%%', padding=3, fontsize=9)
    count = report['models']['transfer']['recordings']
    axes[0].set(xticks=positions, xticklabels=['Wav2Vec2 (primary)', 'CNN (secondary)'],
                ylim=(0, 110), ylabel='Accuracy (%)', title=f'All {count:,} '+('external' if external else 'development')+' recordings')
    axes[0].legend(loc='lower right')
    for policy, title, color, marker in [
        ('stability', 'Temporal stability', '#137d75', 'o'),
        ('matched_margin_center_score', 'Center margin, matched count', '#526b86', 's'),
        ('matched_margin_mean_score', 'Mean margin, matched count', '#bd713b', '^'),
    ]:
        points = sorted([(100*p['coverage'], 100*p['accepted_error'])
                         for p in report['models']['transfer']['policies']
                         if p['policy'] == policy and p['accepted_error'] is not None])
        if points:
            axes[1].plot(*zip(*points), marker=marker, label=title, color=color)
    axes[1].set(xlabel='Automatically accepted recordings (%)', ylabel='Error among accepted recordings (%)',
                title='Wav2Vec2: review policies at equal counts')
    axes[1].set_xlim(0, 100)
    axes[1].set_ylim(bottom=0)
    axes[1].legend(fontsize=8)
    for ax in axes:
        ax.grid(axis='y', alpha=.2)
        ax.set_axisbelow(True)
        ax.spines[['top', 'right']].set_visible(False)
    fig.suptitle('Temporal-window study: '+('external evaluation' if external else 'development results only'), fontsize=14)
    fig.supxlabel('Review flags are not corrected labels. '+('Fixed models and policies; 1,000-clip published external subset.' if external else 'No independent test claim. Each point uses a fixed stability cutoff.'), fontsize=9)
    for suffix in ['png', 'svg']:
        fig.savefig(base/f'development_comparison.{suffix}', dpi=180)
    plt.close(fig)
    print(base/'development_comparison.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    main(parser.parse_args().input)
