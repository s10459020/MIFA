"""Embed the current specification in the static reader for GitHub Pages."""
import json
from pathlib import Path
from l1_source import module_paths

BEGIN = '/* MIFA_DATA_BEGIN */'
END = '/* MIFA_DATA_END */'


def render_reader(root: Path) -> str:
    current = root / 'framework/current'
    principles = json.loads((current / 'principles.json').read_text(encoding='utf-8'))
    paths = ['principles.json', 'l1.schema.json', *module_paths(current)]
    data = {p: json.loads((current / p).read_text(encoding='utf-8')) for p in paths}
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    template = (root / 'docs/index.html').read_text(encoding='utf-8')
    before, rest = template.split(BEGIN, 1)
    _, after = rest.split(END, 1)
    return before + BEGIN + payload + END + after
