"""Simulated trusted host bindings for a narrow fixture, not an AI evaluator."""
from pathlib import Path
import yaml
from engine import Engine, load

ROOT=Path(__file__).resolve().parent

def model():
    return Engine(load(ROOT/'schema.yaml'),load(ROOT/'rules.yaml'),
                  [load(p) for p in sorted((ROOT/'examples').glob('*.yaml'))])

def draft(instruction,args):
    return {'tag':'done','value':'輸入：目標；驗證：檢查構件責任；流程：形成設計；輸出：設計。失敗時回報原因。'}

def review(request):
    # Only these fixture criteria are supported. A real host must verify the evidence.
    terms={'涵蓋目標要求':['目標'], '說明必要構件的責任':['構件責任'],
           '說明流程與失敗處理':['流程','失敗']}
    target=request['target'];checks=[]
    for criterion in request['criteria']:
        if criterion not in terms:
            verdict='unknown'; finding='此測試未定義該判準'
        else:
            missing=[t for t in terms[criterion] if t not in target]
            verdict='fail' if missing else 'pass'
            finding='缺少 '+','.join(missing) if missing else '指定詞項出現在測試產物中'
        checks.append({'criterion':criterion,'verdict':verdict,
                       'evidence':{'reference':'fixture:literal-check','finding':finding}})
    return {'target':target,'context':request['context'],'checks':checks}

def run(drafter=draft,verifier=review):
    return model().run('Research','research.design',{'goal':'說明系統設計'},
                       handlers={'design.draft':drafter},
                       verifiers={} if verifier is None else {'review.check':verifier})

if __name__=='__main__':
    cases={'pass':run(),
           'fail':run(lambda i,a:{'tag':'done','value':'只有輸出'}),
           'unknown':run(verifier=lambda r:{'target':'其他產物','context':r['context'],'checks':[]}),
           'denied':run(verifier=None)}
    print(yaml.safe_dump(cases,allow_unicode=True,sort_keys=False))
