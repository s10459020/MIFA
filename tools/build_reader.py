"""Build a self-contained static reader site from the current specification."""
import argparse
from pathlib import Path
import shutil
from render_reader import render_reader

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('output', type=Path)
args = parser.parse_args()
out = args.output.resolve()
if out.exists():
    raise SystemExit('Choose a new output directory')
out.mkdir(parents=True)
(out / 'index.html').write_text(render_reader(root), encoding='utf-8')
shutil.copytree(root / 'framework/current', out / 'framework/current')
shutil.copy2(root / 'docs/formation.html', out / 'formation.html')
