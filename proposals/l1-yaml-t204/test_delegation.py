from copy import deepcopy
import unittest
from demo import model, draft, review
from test_engine import engine, module, func, lit, var, op, ret, call
from engine import Formation, Invalid, Limit

def perform(bind='v',cap='work.do',result='work.Attempt',args=None):
    return {'perform':{'bind':bind,'capability':cap,'instruction':'完成指定工作',
                       'args':args or {},'result':result}}
def attempt():
    return {'kind':'union','variants':{'done':'Text','failed':'Text','unknown':'Text'}}
def sample(body=None):
    return module('M',types={'work.Attempt':attempt()},functions={
        'work.run':func({},'work.Attempt',body or [perform(),ret(var('v'))])})

class DelegationTests(unittest.TestCase):
    def test_examples_formed(self):
        e=model()
        for n in e.modules: e.form(n)

    def test_accept_and_reject(self):
        e=model();base={'design.draft':draft}
        self.assertEqual(e.run('Research','research.design',{'goal':'完整'},handlers=base,
                               verifiers={'review.check':review})['tag'],'accepted')
        base['design.draft']=lambda i,a:{'tag':'done','value':'只有輸出'}
        r=e.run('Research','research.design',{'goal':'完整'},handlers=base,
                verifiers={'review.check':review})
        self.assertEqual(r['tag'],'rejected'); self.assertIn('目標',r['value'])

    def test_unknown_review_never_accepted(self):
        def unknown(request):
            r=review(request)
            r['checks'][0]['verdict']='unknown'
            return r
        r=model().run('Research','research.design',{'goal':'x'},
                      handlers={'design.draft':draft},verifiers={'review.check':unknown})
        self.assertEqual(r['tag'],'undetermined')

    def test_empty_evidence_never_accepted(self):
        def empty(request):
            r=review(request)
            r['checks'][0]['evidence']['finding']='  '
            return r
        r=model().run('Research','research.design',{'goal':'x'},
                      handlers={'design.draft':draft},verifiers={'review.check':empty})
        self.assertEqual(r['tag'],'undetermined')

    def test_denied_no_dispatch(self):
        calls=[]
        r=engine(sample()).run('M','work.run',{},handlers={'other.do':lambda i,a:calls.append(a)})
        self.assertEqual(r,{'tag':'failed','value':'capability_denied'}); self.assertEqual(calls,[])

    def test_draft_failure_skips_review(self):
        calls=[]
        r=model().run('Research','research.design',{'goal':'x'},handlers={
            'design.draft':lambda i,a:{'tag':'failed','value':'unavailable'}},
            verifiers={'review.check':lambda a:calls.append(a)})
        self.assertEqual(r['tag'],'undetermined'); self.assertEqual(calls,[])

    def test_host_exception_after_effect_unknown_no_retry(self):
        calls=[]
        def handler(i,a):
            calls.append(1); raise RuntimeError('lost acknowledgement')
        r=engine(sample()).run('M','work.run',{},handlers={'work.do':handler})
        self.assertEqual(r['tag'],'unknown'); self.assertEqual(len(calls),1)

    def test_malformed_response_unknown(self):
        for value in ({'tag':'done','value':5},{'tag':'unexpected','value':'x'},None):
            r=engine(sample()).run('M','work.run',{},handlers={'work.do':lambda i,a:value})
            self.assertEqual(r['tag'],'unknown')

    def test_unknown_preserved(self):
        r=engine(sample()).run('M','work.run',{},handlers={'work.do':
            lambda i,a:{'tag':'unknown','value':'unconfirmed'}})
        self.assertEqual(r,{'tag':'unknown','value':'unconfirmed'})

    def test_no_mutation_of_arguments(self):
        m=sample([perform(args={'x':var('x')}),ret(var('v'))])
        m['functions']['work.run']['inputs']={'x':'Map<Text>'}
        original={'x':{'a':'before'}}
        def handler(i,a):
            a['x']['a']='after';return {'tag':'done','value':'ok'}
        self.assertEqual(engine(m).run('M','work.run',original,handlers={'work.do':handler})['tag'],'done')
        self.assertEqual(original,{'x':{'a':'before'}})

    def test_invalid_result_shape(self):
        m=sample();m['types']['work.Attempt']['variants']['unknown']='Int'
        with self.assertRaisesRegex(Formation,'perform result'): engine(m).form('M')

    def test_unknown_argument_and_duplicate_binding(self):
        with self.assertRaisesRegex(Formation,'unknown variable'):
            engine(sample([perform(args={'x':var('absent')}),ret(var('v'))])).form('M')
        with self.assertRaisesRegex(Formation,'duplicate or invalid local'):
            engine(sample([perform(),perform(),ret(var('v'))])).form('M')

    def test_contract_direct_effectful_call_rejected(self):
        m=sample()
        m['functions']['test.f']=func({},'Bool',[ret(lit(True))],
            requires=[op('eq',{'field':[call('work.run'),'value']},lit('x'))])
        # A union cannot be accessed as a record; use a boolean helper instead.
        m['functions']['work.flag']=func({},'Bool',[perform(),ret(lit(True))])
        m['functions']['test.f']['requires']=[call('work.flag')]
        with self.assertRaisesRegex(Formation,'delegated operation in contract'): engine(m).form('M')

    def test_contract_transitive_effect_rejected(self):
        m=sample()
        m['functions']['work.flag']=func({},'Bool',[perform(),ret(lit(True))])
        m['functions']['work.wrap']=func({},'Bool',[ret(call('work.flag'))])
        m['functions']['test.f']=func({},'Bool',[ret(lit(True))],ensures=[call('work.wrap')])
        with self.assertRaisesRegex(Formation,'delegated operation in contract'): engine(m).form('M')

    def test_recursive_effect_graph_rejected(self):
        m=sample()
        m['functions']['work.a']=func({},'Bool',[ret(call('work.b'))])
        m['functions']['work.b']=func({},'Bool',[perform(),ret(call('work.a'))])
        m['functions']['test.f']=func({},'Bool',[ret(lit(True))],requires=[call('work.a')])
        with self.assertRaisesRegex(Formation,'delegated operation in contract'): engine(m).form('M')

    def test_override_makes_contract_impure(self):
        base=module('Base',types={'work.Attempt':attempt()},functions={
            'work.flag':func({},'Bool',[ret(lit(True))]),
            'work.f':func({},'Bool',[ret(lit(True))],requires=[call('work.flag')])})
        child=module('Child',['Base'],functions={
            'work.flag':func({},'Bool',[perform(),ret(lit(True))],redefines=['Base'])})
        with self.assertRaisesRegex(Formation,'delegated operation in contract'): engine(base,child).form('Child')

    def test_override_cannot_expand_capabilities(self):
        base=module('Base',types={'work.Attempt':attempt()},functions={
            'work.run':func({},'work.Attempt',[ret({'variant':{'type':'work.Attempt','tag':'done','value':lit('x')}})])})
        child=module('Child',['Base'],functions={
            'work.run':func({},'work.Attempt',[perform(),ret(var('v'))],redefines=['Base'])})
        with self.assertRaisesRegex(Formation,'inherited capability expansion'): engine(base,child).form('Child')

    def test_indirect_dynamic_expansion_rejected(self):
        base=module('Base',types={'work.Attempt':attempt()},functions={
            'work.flag':func({},'Bool',[ret(lit(True))]),
            'work.run':func({},'Bool',[ret(call('work.flag'))])})
        child=module('Child',['Base'],functions={
            'work.flag':func({},'Bool',[perform(),ret(lit(True))],redefines=['Base'])})
        with self.assertRaisesRegex(Formation,'inherited capability expansion'): engine(base,child).form('Child')

    def test_same_capability_override_allowed(self):
        base=sample();base['name']='Base'
        child=module('Child',['Base'],functions={
            'work.run':func({},'work.Attempt',[perform(),ret(var('v'))],redefines=['Base'])})
        r=engine(base,child).run('Child','work.run',{},handlers={
            'work.do':lambda i,a:{'tag':'done','value':'ok'}})
        self.assertEqual(r['value'],'ok')

    def test_denied_does_not_evaluate_arguments(self):
        m=sample([perform(args={'x':call('work.nested')}),ret(var('v'))])
        m['functions']['work.nested']=func({},'Text',[perform(cap='other.do'),ret(lit('x'))])
        calls=[]
        r=engine(m).run('M','work.run',{},handlers={'other.do':lambda i,a:calls.append(1)})
        self.assertEqual(r['tag'],'failed');self.assertEqual(calls,[])

    def test_pure_contract_still_allowed(self):
        m=sample()
        m['functions']['work.ok']=func({},'Bool',[ret(lit(True))])
        m['functions']['work.run']['requires']=[call('work.ok')]
        self.assertEqual(engine(m).run('M','work.run',{},handlers={
            'work.do':lambda i,a:{'tag':'done','value':'ok'}})['tag'],'done')

    def test_budget_after_effect_not_proof_of_no_effect(self):
        calls=[]
        def handler(i,a): calls.append(1);return {'tag':'done','value':'ok'}
        with self.assertRaises(Limit): engine(sample()).run('M','work.run',{},budget=3,
                                                           handlers={'work.do':handler})
        self.assertEqual(calls,[1])

if __name__=='__main__': unittest.main()
