from copy import deepcopy
import unittest
from demo import model, draft, review, run
from engine import Engine, Formation, Invalid
from test_engine import engine, module, func, lit, ret, call, var
from test_delegation import perform, attempt

def verify(**changes):
    fields={'bind':'v','capability':'review.check','criteria':['a'],
            'target':lit('x'),'context':{},'result':'review.Decision'}
    fields.update(changes)
    return {'verify':fields}

def decision():
    return {'kind':'union','variants':{'pass':'Text','fail':'Text','unknown':'Text'}}

def vm(body):
    return module('M',types={'review.Decision':decision()},functions={
        'work.run':func({},'review.Decision',body)})

def valid_response(req):
    return {'target':req['target'],'context':req['context'],
            'checks':[{'criterion':c,'verdict':'pass','evidence':{
                'reference':'source:'+c,'finding':'observed '+c}} for c in req['criteria']]}

class VerificationTests(unittest.TestCase):
    def test_pass_fail_unknown_and_denied(self):
        self.assertEqual(run()['tag'],'accepted')
        self.assertEqual(run(lambda i,a:{'tag':'done','value':'不足'})['tag'],'rejected')
        self.assertEqual(run(verifier=None)['tag'],'undetermined')
        def unknown(r):
            v=review(r);v['checks'][0]['verdict']='unknown';return v
        self.assertEqual(run(verifier=unknown)['tag'],'undetermined')

    def test_invalid_evidence_and_bindings(self):
        def check(mutate):
            def verifier(r):
                v=review(r);mutate(v);return v
            self.assertEqual(run(verifier=verifier)['tag'],'undetermined')
        mutations=[
            lambda v:v.update(target='other artifact'),
            lambda v:v['context'].update(goal='other goal'),
            lambda v:v['checks'].pop(),
            lambda v:v['checks'].append(deepcopy(v['checks'][0])),
            lambda v:v['checks'][0].update(criterion='extra'),
            lambda v:v['checks'][0].update(verdict='maybe'),
            lambda v:v['checks'][0].update(evidence={}),
            lambda v:v['checks'][0]['evidence'].update(reference=' \n'),
            lambda v:v['checks'][0]['evidence'].update(finding='\t'),
            lambda v:v.update(extra=True),
            lambda v:v.update(checks=None),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate): check(mutate)

    def test_exact_types_in_nested_binding(self):
        e=model()
        request={'target':{'x':[1]},'context':{'n':1},'criteria':['a']}
        response=valid_response(request)
        response['target']={'x':[True]}
        self.assertEqual(e.verify_response(request,response)['tag'],'unknown')
        response=valid_response(request);response['context']={'n':True}
        self.assertEqual(e.verify_response(request,response)['tag'],'unknown')

    def test_verifier_mutation_cannot_rebind(self):
        def mutate(r):
            r['context']['goal']='other';return review(r)
        self.assertEqual(run(verifier=mutate)['tag'],'undetermined')

    def test_exception_is_unknown(self):
        def fail(r): raise RuntimeError('unavailable')
        self.assertEqual(run(verifier=fail)['tag'],'undetermined')

    def test_perform_registry_cannot_grant_verification(self):
        e=engine(vm([verify(),ret(var('v'))]))
        calls=[]
        result=e.run('M','work.run',{},handlers={'review.check':lambda *a:calls.append(a)})
        self.assertEqual(result['tag'],'unknown');self.assertEqual(calls,[])
        result=e.run('M','work.run',{},verifiers={'review.check':valid_response})
        self.assertEqual(result['tag'],'pass')

    def test_verifier_registry_cannot_grant_perform(self):
        m=module('M',types={'work.Attempt':attempt()},functions={
            'work.run':func({},'work.Attempt',[perform(cap='review.check'),ret(var('v'))])})
        result=engine(m).run('M','work.run',{},verifiers={'review.check':valid_response})
        self.assertEqual(result['tag'],'failed')

    def test_criteria_and_result_static_validation(self):
        for criteria in ([],[' '],['a','a']):
            with self.subTest(criteria=criteria), self.assertRaises(Invalid):
                engine(vm([verify(criteria=criteria),ret(var('v'))])).form('M')
        with self.assertRaisesRegex(Formation,'verify result'):
            m=vm([verify(),ret(var('v'))]);m['types']['review.Decision']['variants']['pass']='Int'
            engine(m).form('M')

    def test_contract_cannot_reach_verification(self):
        m=vm([verify(),ret(var('v'))])
        m['functions']['work.flag']=func({},'Bool',[verify(),ret(lit(True))])
        m['functions']['work.test']=func({},'Bool',[ret(lit(True))],requires=[call('work.flag')])
        with self.assertRaisesRegex(Formation,'delegated operation in contract'): engine(m).form('M')

    def test_direct_parent_ceiling_after_reduction(self):
        base=module('Base',types={'work.Attempt':attempt()},functions={
            'work.flag':func({},'Bool',[perform(),ret(lit(True))]),
            'work.run':func({},'Bool',[ret(call('work.flag'))])})
        child=module('Child',['Base'],functions={
            'work.flag':func({},'Bool',[ret(lit(True))],redefines=['Base'])})
        grand=module('Grand',['Child'],functions={
            'work.run':func({},'Bool',[perform(),ret(lit(True))],redefines=['Base'])})
        e=engine(base,child,grand)
        self.assertEqual(e.capabilities(e.form('Child'))['work.run'],set())
        with self.assertRaisesRegex(Formation,'inherited capability expansion work.run'): e.form('Grand')

    def test_role_switch_not_same_capability(self):
        base=module('Base',types={'work.Attempt':attempt(),'review.Decision':decision()},functions={
            'work.run':func({},'Bool',[perform(cap='review.check'),ret(lit(True))])})
        child=module('Child',['Base'],functions={
            'work.run':func({},'Bool',[verify(),ret(lit(True))],redefines=['Base'])})
        with self.assertRaisesRegex(Formation,'inherited capability expansion work.run'): engine(base,child).form('Child')

    def test_fail_precedes_unknown_and_order_is_canonical(self):
        e=model()
        req={'target':'x','context':{},'criteria':['a','b']}
        r=valid_response(req);r['checks'][0]['verdict']='unknown';r['checks'][1]['verdict']='fail'
        r['checks'].reverse();result=e.verify_response(req,r)
        self.assertEqual(result['tag'],'fail')
        import json
        self.assertEqual([x['criterion'] for x in json.loads(result['value'])],['a','b'])

if __name__=='__main__': unittest.main()
