"""Simulated host bindings. These deterministic fixtures do not interpret natural language."""
from pathlib import Path
import yaml
from engine import Engine, load

ROOT=Path(__file__).resolve().parent

def model():
    return Engine(load(ROOT/'schema.yaml'),load(ROOT/'rules.yaml'),
                  [load(p) for p in sorted((ROOT/'examples').glob('*.yaml'))])

def draft(instruction,args):
    return {'tag':'done','value':'輸入 → 驗證 → 輸出'}

def review(instruction,args):
    # A narrow, deterministic oracle for this fixture only.
    missing=[part for part in ('輸入','驗證','輸出') if part not in args['design']]
    report={'verdict':'fail' if missing else 'pass',
            'evidence':'缺少 '+','.join(missing) if missing else '指定三項均出現在測試內容'}
    return {'tag':'done','value':report}

def run(bindings):
    return model().run('Research','research.design',{'goal':'包含輸入、驗證、輸出'},handlers=bindings)

if __name__=='__main__':
    cases={
        'pass':{'design.draft':draft,'review.check':review},
        'fail':{'design.draft':lambda i,a:{'tag':'done','value':'只有輸出'},'review.check':review},
        'unknown':{'design.draft':draft,'review.check':lambda i,a:{'tag':'done','value':
                    {'verdict':'unknown','evidence':'資料不足'}}},
        'denied':{'design.draft':draft},
    }
    print(yaml.safe_dump({n:run(b) for n,b in cases.items()},allow_unicode=True,sort_keys=False))
