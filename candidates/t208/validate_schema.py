"""Check each normalized module against the candidate's structural schema."""
from pathlib import Path
from runtime import Model, State, read, Invalid
ROOT=Path(__file__).parent
schema=Model(ROOT/'schema','Format')
for path in sorted((ROOT/'modules').glob('*.yaml')):
    d=read(path)
    normalized={'extends':d.get('extends',[]),'components':{}}
    for name,c in d['components'].items():
        x={k:c.get(k,{}) for k in ('types','functions','relations','invariants','guidance')}
        x['functions']={n:{'requires':[],'ensures':[],'redefines':[],'description':'','visibility':'public',**f} for n,f in x['functions'].items()}
        normalized['components'][name]=x
    for c in normalized['components'].values():
        for f in c['functions'].values():
            for statement in f['body']:
                if 'flow' in statement:
                    for key,node in statement['flow']['steps'].items():
                        defaults={k:None for k in ('next','success','failure','result','scope','description','sources','allowed','branches','conditions','perform','verify')}
                        statement['flow']['steps'][key]={**defaults,**node}
    if not schema.valid(normalized,'Meta.Module',State()):raise Invalid('schema mismatch '+path.name)
    Model(ROOT/'modules',path.stem)
    print(path.name,'OK')
