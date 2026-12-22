"""Reproduce R11 review findings without changing the candidate."""
import json
from .test_control import control_fixture
from .kernel import Kernel

def run():
    findings={}
    m,s,d=control_fixture()
    branch=m['modules']['Stock']['bodies']['inventory']['reserve'][0]
    branch['else']=[{'kind':'return','value':{'kind':'nonsense'}}]
    k=Kernel(d,20000000)
    findings['invalid_unreached_expression_accepted']=k.call('valid_model',[m,d])
    findings['normal_call_still_succeeds']=k.call('execute',[m,s,'Order','order','buy',{'qty':1},d])['value']
    m,s,d=control_fixture()
    branch=m['modules']['Stock']['bodies']['inventory']['reserve'][0]
    branch['else']=[{'kind':'set','target':'missing','value':{'kind':'lit','value':0}},
                    {'kind':'return','value':{'kind':'lit','value':0}}]
    findings['undeclared_unreached_write_accepted']=Kernel(d,20000000).call('valid_model',[m,d])
    return findings

if __name__=='__main__': print(json.dumps(run(),indent=2))
