import copy, json, pathlib, sys, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from runtime import Model, State, Ref, Invalid, merge, state_digest, context_digest
from reader import render
import yaml

class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.m=Model(ROOT/'modules','Outcome')
    def setUp(self):self.s=State()
    def call(self,name,**args):
        v,self.s=self.m.call(name,args,self.s);return v
    def task(self):
        self.call('Plan.add_task',id='T1',purpose='研究',type='RESEARCH')
        return Ref('Plan.Task','T1')
    def test_all_models(self):
        for name in ('Project','Feedback','Plan','Outcome'):Model(ROOT/'modules',name)
    def test_inventory(self):
        manifest=json.loads((ROOT/'identity-map.json').read_text())
        functions=[v for k,v in manifest['identities'].items() if k.startswith('F')]
        self.assertEqual(set(functions),set(self.m.functions));self.assertEqual(len(functions),32)
    def test_shared_parent_once(self):
        self.assertEqual(len(self.m.modules),4);self.assertIn('Plan.Task',self.m.types)
    def test_project_unique(self):
        self.call('Project.init_project',id='p')
        with self.assertRaises(Invalid):self.call('Project.init_project',id='p2')
        self.assertEqual(len(self.s.rows),1)
    def test_required_input(self):
        with self.assertRaises(Invalid):self.call('Plan.add_task',id='T',purpose=' ',type='RESEARCH')
        with self.assertRaises(Invalid):self.call('Plan.add_task',id='T',purpose='x',type='UNKNOWN')
    def test_task_lifecycle(self):
        t=self.task();self.call('Plan.start_task',t=t)
        self.assertEqual(self.s.row(t)['state'],'ACTIVE')
        with self.assertRaises(Invalid):self.call('Plan.start_task',t=t)
    def test_dependency_cycle(self):
        a=self.task();self.call('Plan.add_task',id='T2',purpose='二',type='REVIEW')
        b=Ref('Plan.Task','T2')
        self.call('Plan.link_dep',t=a,pre=b)
        with self.assertRaises(Invalid):self.call('Plan.link_dep',t=b,pre=a)
        self.assertEqual(len(self.s.links),1)
    def test_dependency_admission(self):
        a=self.task();self.call('Plan.add_task',id='T2',purpose='二',type='REVIEW')
        b=Ref('Plan.Task','T2');self.call('Plan.link_dep',t=a,pre=b)
        with self.assertRaises(Invalid):self.call('Plan.start_task',t=a)
        self.assertEqual(self.s.row(a)['state'],'PENDING')
    def test_check_gate(self):
        t=self.task();self.call('Plan.start_task',t=t)
        self.call('Plan.add_check',id='C1',title='驗收')
        c=Ref('Plan.Check','C1');self.call('Plan.link_check',t=t,c=c)
        with self.assertRaises(Invalid):self.m.call('Plan.complete_task',{'t':t,'note':None},self.s,flow=True)
        self.call('Plan.complete_check',c=c)
        _,self.s=self.m.call('Plan.complete_task',{'t':t,'note':None},self.s,flow=True)
        self.assertEqual(self.s.row(t)['state'],'DONE')
    def test_feedback_optional(self):
        self.call('Feedback.add_feedback',id='f',content='意見')
        self.assertIsNone(self.s.row(Ref('Feedback.Feedback','f'))['context'])
    def test_flow_only(self):
        with self.assertRaises(Invalid):self.call('Feedback.get_issues')
    def test_outcome_cardinality(self):
        self.call('Outcome.add_aspect',id='a',title='方向')
        a=Ref('Outcome.Aspect','a')
        self.call('Outcome.add_target',a=a,id='g',criteria='可驗收',weight=2)
        self.assertEqual(len(self.s.links),1)
        with self.assertRaises(Invalid):self.call('Outcome.add_target',a=a,id='bad',criteria='x',weight=0)
        self.assertEqual(len(self.s.links),1)
    def test_progress(self):
        self.call('Outcome.add_aspect',id='a',title='方向');a=Ref('Outcome.Aspect','a')
        v,_=self.m.call('Outcome.calculate_progress',{'a':a},self.s)
        self.assertIsNone(v)
        self.call('Outcome.add_target',a=a,id='g',criteria='達成',weight=2)
        v,_=self.m.call('Outcome.calculate_progress',{'a':a},self.s);self.assertEqual(v,0)
    def test_unknown_flow(self):
        v,s=self.m.call('Outcome.outcome_planning',{'purpose':'規劃'},self.s)
        self.assertEqual(v,'UNKNOWN');self.assertEqual(s.rows,{})
    def test_flow_verified(self):
        def host(kind,node,s,env):
            if kind=='read':return 'known'
            if kind=='perform':return {'tag':'done','value':'covered'}
            return None
        v,_=self.m.call('Outcome.outcome_planning',{'purpose':'規劃'},self.s,host=host,grants={'flow.decide'})
        self.assertEqual(v,'DONE')
    def test_flow_no_grant(self):
        v,_=self.m.call('Outcome.outcome_planning',{'purpose':'規劃'},self.s,host=lambda *a:'known')
        self.assertEqual(v,'BLOCKED')
    def test_flow_invalid_branch(self):
        def host(kind,*a):return 'known' if kind=='read' else {'tag':'done','value':'invented'}
        v,_=self.m.call('Outcome.outcome_planning',{'purpose':'規劃'},self.s,host=host,grants={'flow.decide'})
        self.assertEqual(v,'UNKNOWN')
    def test_flow_verify_bound(self):
        def host(kind,node,s,env):
            if kind=='read':return 'known'
            if kind=='perform':return {'tag':'done','value':'change'}
            if kind=='select':return ('Plan.planning',{'purpose':'規劃'})
            if kind=='verify':return {'target':'wrong','context':context_digest(env),'checks':[]}
        v,_=self.m.call('Outcome.outcome_planning',{'purpose':'規劃'},self.s,host=host,grants={'flow.decide','flow.verify'})
        self.assertEqual(v,'UNKNOWN')
    def test_execute_task_flow(self):
        t=self.task();self.call('Plan.start_task',t=t)
        self.call('Plan.add_check',id='C1',title='驗收')
        c=Ref('Plan.Check','C1');self.call('Plan.link_check',t=t,c=c)
        def host(kind,node,s,env):
            if kind=='read':
                self.assertTrue(all(typ in node['sources'] for typ,_ in s.rows))
                return 'known'
            if kind=='perform':
                choices={'suspension':'clear','type':'IMPLEMENTATION','implementation':'ready',
                         'assess':'pass' if s.row(c)['state']=='DONE' else 'check'}
                return {'tag':'done','value':choices.get(node.get('name'),'blocked')}
            if kind=='select':
                if node['name']=='check':return 'Plan.complete_check',{'c':c}
                if node['name']=='complete':return 'Plan.complete_task',{'t':t,'note':None}
        v,self.s=self.m.call('Plan.execute_task',{'t':t},self.s,host=host,grants={'flow.decide'})
        self.assertEqual(v,'DONE');self.assertEqual(self.s.row(t)['state'],'DONE')
    def test_merge(self):
        a='{"section":"S001","sections":[{"id":"S001","result":"a"}]}'
        b='{"sections":[{"id":"S001","result":"a"},{"id":"S002","result":"b"}]}'
        self.assertEqual(len(json.loads(merge(a,b))['sections']),2)
        with self.assertRaises(Invalid):merge(a,'{"sections":[{"id":"S001","result":"different"}]}')
    def test_duplicate_yaml_key(self):
        from runtime import read
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'x.yaml';p.write_text('a: 1\na: 2\n')
            with self.assertRaises(Invalid):read(p)
    def test_source_cycle(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);(p/'A.yaml').write_text('extends: [B]\ncomponents: {}\n')
            (p/'B.yaml').write_text('extends: [A]\ncomponents: {}\n')
            with self.assertRaises(Invalid):Model(p,'A')
    def test_extension_and_redefinition(self):
        base={'components':{'X':{'types':{'State':{'kind':'enum','values':['a'],'open':True}},
            'functions':{'number':{'inputs':{'x':'Int'},'result':'Int','body':[{'return':'x + 1'}]}}}}}
        child={'extends':['Base'],'components':{'X':{
            'types':{'State':{'kind':'enum_extension','values':['b']}},
            'functions':{'number':{'inputs':{'x':'Int'},'result':'Int','redefines':['Base'],
                'body':[{'let':{'y':'x + 2'}},{'if':{'condition':'y > 0','then':[{'return':'y'}],'else':[{'return':'0'}]}}]}}}}}
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);(p/'Base.yaml').write_text(yaml.safe_dump(base));(p/'Child.yaml').write_text(yaml.safe_dump(child))
            m=Model(p,'Child');self.assertEqual(set(m.types['X.State']['values']),{'a','b'})
            self.assertEqual(m.call('X.number',{'x':2},State())[0],4)
            child['components']['X']['functions']['number'].pop('redefines')
            (p/'Child.yaml').write_text(yaml.safe_dump(child))
            with self.assertRaises(Invalid):Model(p,'Child')
    def test_expression_call(self):
        d={'components':{'X':{'functions':{
            'inc':{'inputs':{'x':'Int'},'result':'Int','body':[{'return':'x + 1'}]},
            'twice':{'inputs':{'x':'Int'},'result':'Int','body':[{'return':'X.inc(x=X.inc(x=x))'}]}}}}}
        with tempfile.TemporaryDirectory() as t:
            p=pathlib.Path(t);(p/'X.yaml').write_text(yaml.safe_dump(d))
            m=Model(p,'X');self.assertEqual(m.call('X.twice',{'x':2},State())[0],4)
    def test_reader(self):
        h=render(ROOT/'modules','Project')
        self.assertIn('<svg',h);self.assertIn('Project.init_project',h)
    def test_semantic_work_and_verification(self):
        doc={'components':{'X':{'types':{
            'WorkTag':{'kind':'enum','values':['done','failed','unknown'],'open':False},
            'CheckTag':{'kind':'enum','values':['pass','fail','unknown'],'open':False},
            'Work':{'kind':'record','fields':{'tag':'X.WorkTag','value':'Text'}},
            'Check':{'kind':'record','fields':{'tag':'X.CheckTag','value':'Text'}}},
            'functions':{'review':{'inputs':{'text':'Text'},'result':'X.Check','body':[
                {'perform':{'bind':'work','capability':'work','instruction':'分析','args':{'text':'input.text'},'result':'X.Work'}},
                {'verify':{'bind':'check','capability':'check','criteria':['有依據'],'target':'work','context':{'source':'input.text'},'result':'X.Check'}},
                {'return':'check'}]}}}}}
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d)/'X.yaml').write_text(yaml.safe_dump(doc,allow_unicode=True))
            m=Model(d,'X')
            def host(kind,req,s,env):
                if kind=='perform':return {'tag':'done','value':'分析結果'}
                return {'target':req['target'],'context':req['context'],'checks':[{'criterion':'有依據','verdict':'pass','evidence':{'reference':'doc:1','finding':'符合'}}]}
            v,_=m.call('X.review',{'text':'來源'},State(),host=host,grants={'work','check'})
            self.assertEqual(v['tag'],'pass')
            v,_=m.call('X.review',{'text':'來源'},State(),host=host,grants={'work'})
            self.assertEqual(v['tag'],'unknown')

if __name__=='__main__':unittest.main()
