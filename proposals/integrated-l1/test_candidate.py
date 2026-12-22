import json,unittest,copy
from runtime import Runtime,Rejected,Unknown,empty_graph
from reference import Legacy,LegacyError
from static_check import check
from kernel import Kernel,Fault
from graph import merge,GraphFault,ref
from ast_tools import L,V,P,C,I,B

class CandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Runtime();cls.legacy=Legacy()
    def test_model_self_description_and_static(self):
        self.assertTrue(check(self.r))
        f=self.r.functions
        for node in [L(4),V('x'),I(L(False),V('x'),L(2)),B('x',L(3),P('sub',V('x'),L(1))),
                     C('contains',L([1,2]),L(2))]:
            k=Kernel(f,10000000)
            self.assertEqual(k.evaluate(node,{'x':7}),k.call('eval',[node,{'x':7},f]))
        self.assertTrue(self.r.call('valid',self.r.model,'Model',self.r.types,fuel=100000000))
        k=Kernel(f,10000000)
        env={'value':self.r.types['Field'],'type':'Type','types':self.r.types}
        self.assertTrue(k.call('eval',[f['valid']['body'],env,f]))
        self.assertEqual(k.call('eval',[f['F001']['body'],
            {'graph':empty_graph(),'input':{'id':'P'}},f]),
            self.r.call('F001',empty_graph(),{'id':'P'}))
    def test_unreachable_invalid_expressions_rejected(self):
        f=copy.deepcopy(self.r.functions)
        for bad in [V('missing'),P('not_a_primitive',L(1)),C('missing'),P('sub',L(1))]:
            node=I(L(True),L(1),bad)
            self.assertFalse(Kernel(f,10000000).call('valid_expr',[node,[],f,self.r.model['primitives']]))
    def test_unreachable_graph_field_rejected(self):
        r=copy.copy(self.r);r.model=copy.deepcopy(self.r.model);r.functions=r.model['functions']
        f=r.functions['F029'];f['body']=I(L(True),f['body'],P('graph_set',V('graph'),P('get',V('input'),L('t')),L('missing_field'),L(1)))
        with self.assertRaisesRegex(Rejected,'unknown field'):check(r)
    def test_foreign_write_rejected(self):
        r=copy.copy(self.r);r.model=copy.deepcopy(self.r.model);r.functions=r.model['functions']
        f=r.functions['F029']
        foreign=P('put',L({}),L('$ref'),P('ref_key',L('D004'),L('T')))
        f['body']=I(L(True),f['body'],P('graph_set',V('graph'),foreign,L('state'),L('DONE')))
        with self.assertRaisesRegex(Rejected,'foreign mutation'):check(r)
    def test_all_primitive_operations_match_legacy(self):
        r=self.r;g=empty_graph();seen=set()
        R=lambda t,i:ref(t,i)
        seq=[
          ('F001',{'id':'P'}),('F003',{'id':'F','content':'feedback'}),
          ('F004',{'id':'I','title':'issue','content':'first'}),
          ('F005',{'i':R('D003','I'),'title':'issue','content':'second'}),
          ('F006',{'f':R('D002','F'),'confirmed':True}),
          ('F007',{'i':R('D003','I'),'confirmed':True}),
          ('F025',{'id':'A','title':'aspect'}),
          ('F026',{'a':R('D006','A'),'id':'T','criteria':'proof','weight':2}),
          ('F010',{'id':'T1','purpose':'work','type':'IMPLEMENTATION'}),
          ('F014',{'id':'C','title':'verify'}),
          ('F015',{'t':R('D004','T1'),'c':R('D005','C')}),
          ('F027',{'t':R('D007','T'),'c':R('D005','C')}),
          ('F031',{'a':R('D006','A')}),
          ('F019',{'t':R('D004','T1')}),
          ('F017',{'c':R('D005','C')}),
          ('F029',{'t':R('D007','T')}),
          ('F020',{'t':R('D004','T1'),'note':'{"sections":[{"id":"S001","result":"ok"}]}'}),
          ('F030',{'t':R('D007','T')}),
          ('F018',{'c':R('D005','C')}),
          ('F028',{'t':R('D007','T'),'c':R('D005','C')}),
          ('F016',{'t':R('D004','T1'),'c':R('D005','C')}),
          ('F010',{'id':'T2','purpose':'next','type':'RESEARCH'}),
          ('F011',{'t':R('D004','T2'),'purpose':'revised','type':'REVIEW'}),
          ('F012',{'t':R('D004','T2'),'pre':R('D004','T1')}),
          ('F013',{'t':R('D004','T2'),'pre':R('D004','T1')}),
          ('F021',{'t':R('D004','T2'),'note':'{"reason":"stop"}'}),
          ('F010',{'id':'T3','purpose':'clear','type':'REVIEW'}),
          ('F002',{'p':R('D001','P')}),
          ('F022',{'p':R('D001','P'),'t':R('D004','T3'),'confirmed':True})]
        for op,inputs in seq:
            with self.subTest(op=op):
                spec,normalized=r.prepare(op,inputs,g)
                expected,eg=self.legacy.run(op,normalized,g)
                out=r.call(spec['function'],g,normalized)
                self.assertEqual(out['result'],expected);self.assertEqual(out['state'],eg)
                r.check_graph(eg);g=eg;seen.add(op)
        self.assertEqual(seen, {k for k,v in r.operations.items() if k.startswith('F') and not v['flow'] and k!='F009'})
    def test_rejections_and_atomicity(self):
        r=self.r;g=empty_graph()
        _,g=r.invoke('F001',{'id':'P'},g)
        original=copy.deepcopy(g)
        for op,inp in [('F001',{'id':'P'}),('F003',{'id':'F','content':'  '}),
                       ('F002',{'p':ref('D001','missing')}),
                       ('F003',{'id':'F','content':'ok','extra':1})]:
            with self.subTest(op=op),self.assertRaises(Rejected):r.invoke(op,inp,g)
            self.assertEqual(g,original)
        with self.assertRaises(Rejected):r.invoke('F004',{'id':'I','title':'a','content':'b'},g)
    def test_dependency_cycle_and_cardinality(self):
        r=self.r;g=empty_graph()
        for i in ('1','2'):
            _,g=r.invoke('F010',{'id':i,'purpose':'work','type':'RESEARCH'},g)
        a,b=ref('D004','1'),ref('D004','2')
        _,g=r.invoke('F012',{'t':a,'pre':b},g)
        before=copy.deepcopy(g)
        with self.assertRaisesRegex(Rejected,'C008'):r.invoke('F012',{'t':b,'pre':a},g)
        self.assertEqual(g,before)
        bad=copy.deepcopy(g);bad['objects']['D007:T']={'type':'D007','attrs':{'id':'T','criteria':'x','weight':1,'state':'OPEN'}}
        with self.assertRaisesRegex(Rejected,'cardinality'):r.check_graph(bad)
    def test_flow_task_lifecycle(self):
        r=self.r;g=empty_graph();t=ref('D004','T');c=ref('D005','C')
        for op,inp in [('F010',{'id':'T','purpose':'work','type':'IMPLEMENTATION'}),
                       ('F014',{'id':'C','title':'verify'}),
                       ('F015',{'t':t,'c':c}),('F019',{'t':t})]:
            _,g=r.invoke(op,inp,g)
        def driver(op,node,graph,inputs):
            if node['kind']=='decision':
                return {'N034':'clear','N016':'IMPLEMENTATION','N018':'ready',
                        'N022':'check' if graph['objects']['D005:C']['attrs']['state']=='OPEN' else 'pass'}[node['id']]
            if node['id']=='N027':return 'F017',{'c':c}
            if node['id']=='N023':return 'F020',{'t':t,'note':'{"sections":[{"id":"S001","result":"ok"}]}'}
            raise AssertionError(node)
        status,out=r.run_flow('F024',{'t':t},g,driver)
        self.assertEqual(status,'DONE')
        self.assertEqual(out['objects']['D004:T']['attrs']['state'],'DONE')
        self.assertEqual(out['objects']['D005:C']['attrs']['state'],'DONE')
        self.assertEqual(g['objects']['D004:T']['attrs']['state'],'ACTIVE')
    def test_outcome_replan_composition(self):
        r=self.r;g=empty_graph()
        for op,inp in [('F025',{'id':'A','title':'aspect'}),
                       ('F026',{'a':ref('D006','A'),'id':'T','criteria':'proof','weight':1})]:
            _,g=r.invoke(op,inp,g)
        def driver(op,n,graph,inp):
            if op=='F032':
                if n['id']=='N002':return 'change'
                if n['id']=='N003':return 'F023',{'purpose':inp['purpose']}
                if n['id']=='N005':return 'covered'
            if op=='F023':
                if n['id']=='N029':return 'clear'
                if n['id']=='N030':return 'keep'
                if n['id']=='N009':return 'done' if 'D004:T1' in graph['objects'] else 'change'
                if n['id']=='N010':return 'F010',{'id':'T1','purpose':'verify','type':'REVIEW'}
            raise AssertionError((op,n['id']))
        status,out=r.run_flow('F032',{'purpose':'plan'},g,driver)
        self.assertEqual(status,'DONE')
        self.assertIn('D004:T1',out['objects'])
        self.assertEqual(out['objects']['D007:T']['attrs']['state'],'OPEN')
    def test_reconciliation_flow_inside_task(self):
        r=self.r;g=empty_graph();t=ref('D004','T')
        for op,inp in [('F003',{'id':'F','content':'feedback'}),
                       ('F010',{'id':'T','purpose':'reconcile','type':'RECONCILIATION'}),
                       ('F019',{'t':t})]:
            _,g=r.invoke(op,inp,g)
        def driver(op,n,graph,inputs):
            ident=n['id']
            if op=='F024':
                if ident in ('N034','N016','N022'):
                    return {'N034':'clear','N016':'RECONCILIATION','N022':'pass'}[ident]
                if ident=='N019':return 'F008',{}
                if ident=='N023':return 'F020',{'t':t,'note':'{"reason":"done"}'}
            if op=='F008':
                if ident=='N002':return 'done' if 'D002:F' not in graph['objects'] else 'change'
                if ident=='N003':
                    if 'D003:I' not in graph['objects']:
                        return 'F004',{'id':'I','title':'topic','content':'feedback'}
                    return 'F006',{'f':ref('D002','F'),'confirmed':True}
            raise AssertionError((op,ident))
        status,out=r.run_flow('F024',{'t':t},g,driver)
        self.assertEqual(status,'DONE')
        self.assertIn('D003:I',out['objects'])
        self.assertNotIn('D002:F',out['objects'])
        self.assertEqual(out['objects']['D004:T']['attrs']['state'],'DONE')
    def test_query_and_flow_guard(self):
        r=self.r;g=empty_graph()
        g=r.call('F004',g,{'id':'I','title':'topic','content':'text'})['state']
        node=next(n for n in r.operations['F023']['flow']['steps'] if n['id']=='N008')
        result,out=r.invoke('F009',{},g,_node=node)
        self.assertEqual(result,[ref('D003','I')]);self.assertEqual(out,g)
        with self.assertRaises(Rejected):r.invoke('F009',{},g)
    def test_flow_unknown_and_scope(self):
        r=self.r;g=empty_graph()
        with self.assertRaises(Unknown):r.run_flow('F032',{'purpose':'x'},g,lambda *a:'unknown' if False else 'bad')
        with self.assertRaises(Rejected):r.run_flow('F023',{'purpose':'x'},g,lambda *a:'done')
    def test_note_merge(self):
        a='{"sections":[{"id":"S001","result":"a"}],"reason":"x"}'
        b='{"sections":[{"id":"S001","result":"a"},{"id":"S002","result":"b"}]}'
        self.assertEqual(len(json.loads(merge(a,b))['sections']),2)
        with self.assertRaises(GraphFault):merge(a,'{"sections":[{"id":"S001","result":"different"}]}')
        with self.assertRaises(GraphFault):merge(None,'invalid')
    def test_progress_and_empty_result(self):
        r=self.r;g=empty_graph();a=ref('D006','A')
        _,g=r.invoke('F025',{'id':'A','title':'aspect'},g)
        self.assertIsNone(r.invoke('F031',{'a':a},g)[0])
        for ident,weight in [('T1',1),('T2',2)]:
            _,g=r.invoke('F026',{'a':a,'id':ident,'criteria':'proof','weight':weight},g)
        _,g=r.invoke('F029',{'t':ref('D007','T1')},g)
        self.assertAlmostEqual(r.invoke('F031',{'a':a},g)[0],100/3)
        with self.assertRaises(Rejected):r.invoke('F026',{'a':a,'id':'T3','criteria':'proof','weight':0},g)
    def test_flow_cannot_complete_another_task(self):
        r=self.r;g=empty_graph()
        for ident in ('T1','T2'):
            _,g=r.invoke('F010',{'id':ident,'purpose':'work','type':'IMPLEMENTATION'},g)
            _,g=r.invoke('F019',{'t':ref('D004',ident)},g)
        def driver(op,n,graph,inp):
            if n['id'] in ('N034','N016','N018','N022'):
                return {'N034':'clear','N016':'IMPLEMENTATION','N018':'ready','N022':'pass'}[n['id']]
            if n['id']=='N023':return 'F020',{'t':ref('D004','T2'),'note':'{"reason":"done"}'}
            raise AssertionError(n['id'])
        status,out=r.run_flow('F024',{'t':ref('D004','T1')},g,driver)
        self.assertEqual(status,'UNKNOWN');self.assertEqual(out,g)
    def test_command_resolution(self):
        from cli import tokens,resolve
        r=self.r;g=empty_graph()
        op,args=resolve(r,tokens('F001 "project one"'),g)
        self.assertEqual((op,args),('F001',{'id':'project one'}))
        _,g=r.invoke(op,args,g)
        op,info=resolve(r,tokens('"project one"'),g)
        self.assertIsNone(op);self.assertEqual(info['instance'],ref('D001','project one'))
if __name__=='__main__':unittest.main(verbosity=2)
