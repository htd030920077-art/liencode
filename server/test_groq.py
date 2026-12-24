"""Groq Free tests. All network calls are mocked or explicitly blocked."""
import io, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import app, team

class GroqFree(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for ctx in (patch.object(app,'DB',Path(tmp.name)/'test.sqlite'),
                    patch.object(app,'PG',''),patch.object(app,'PASSWORD','local-test-password-123456'),
                    patch.object(team,'STORED',{}),patch.object(team,'PAID_API_ALLOWED',False),
                    patch.dict(os.environ,{'GROQ_API_KEY':'','GROQ_FREE_PLAN_CONFIRMED':'0'})):
            ctx.start(); self.addCleanup(ctx.stop)
        self.key='gsk_fixture_not_real_api_key'
    def connect(self):
        return app.save_provider(dict(provider='Groq',model=team.GROQ_MODEL,key=self.key,free_confirmed=True))
    def payload(self):
        return dict(model=team.GROQ_MODEL,messages=[dict(role='system',content='Return JSON.'),dict(role='user',content='{}')],
                    max_completion_tokens=1024,response_format={'type':'json_object'},reasoning_effort='none')
    def test_require_free_confirmation_exact_model_and_prefix(self):
        for override in ({'free_confirmed':False},{'model':'qwen/other'},{'key':'fixture-incorrect-key'}):
            data=dict(provider='Groq',model=team.GROQ_MODEL,key=self.key,free_confirmed=True);data.update(override)
            with self.assertRaises(ValueError): app.save_provider(data)
        self.assertNotIn('Groq',team.STORED)
        self.assertTrue(self.connect()['Groq']['configured'])
    def test_keys_encrypted_and_other_providers_preserved(self):
        app.save_provider(dict(provider='OpenRouter',model=team.FREE_MODEL,key='fixture-openrouter'))
        result=self.connect()
        self.assertTrue(result['OpenRouter']['configured'])
        self.assertNotIn(self.key,str(result))
        with app.db() as c:
            sealed=c.execute("SELECT sealed FROM liencode_settings").fetchone()[0]
        self.assertNotIn(self.key,sealed)
        team.STORED={}
        app.load_vault()
        self.assertEqual(team.settings('Groq'),(self.key,team.GROQ_MODEL))
    def test_environment_requires_free_confirmation(self):
        with patch.dict(os.environ,{'GROQ_API_KEY':self.key,'GROQ_MODEL':team.GROQ_MODEL}):
            self.assertFalse(team.available()['Groq'])
            with patch.dict(os.environ,{'GROQ_FREE_PLAN_CONFIRMED':'1'}):
                self.assertTrue(team.available()['Groq'])
    def test_adapter_uses_qwen_json_only(self):
        self.connect()
        good={'choices':[{'finish_reason':'stop','message':{'content':'{"summary":"ok"}'}}],'usage':{'total_tokens':15}}
        with patch.object(app,'remote',return_value=good) as remote:
            self.assertEqual(team.request('Groq','test',{},app.remote),({'summary':'ok'},15))
        url,key,method,payload=remote.call_args.args
        self.assertEqual((url,key,method),(team.URL['Groq'],self.key,'POST'))
        self.assertEqual(payload['model'],team.GROQ_MODEL)
        self.assertEqual(payload['response_format'],{'type':'json_object'})
        self.assertEqual(payload['reasoning_effort'],'none')
        self.assertLessEqual(team.groq_reservation(payload),team.GROQ_TPM)
    def test_http_boundary_blocks_unconfirmed_key_other_model_and_extra_fields(self):
        p=self.payload()
        with patch.object(app,'urlopen') as network:
            with self.assertRaises(ValueError):app.remote(team.URL['Groq'],self.key,'POST',p)
            self.connect()
            for payload in (dict(p,model='paid'),dict(p,tools=[]),dict(p,max_completion_tokens=100000),dict(p,reasoning_effort='high'),dict(p,models=['paid'])):
                with self.assertRaises(ValueError):app.remote(team.URL['Groq'],self.key,'POST',payload)
            with self.assertRaises(ValueError):app.remote(team.URL['Groq'],'gsk_other','POST',p)
            network.assert_not_called()
    @staticmethod
    def response(obj,tokens=15):
        return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(obj)}}],'usage':{'total_tokens':tokens}}
    def test_existing_database_checkpoint_fits_scope(self):
        self.connect()
        files={'database/init.sql':'CREATE TABLE products (id INT);\n'*100,
               'database/schema.json':'{"table":"users"}'*140}
        context={'goal':'Build a personalized shop','files':files,'blocked':[],
                 'task':'Implement auth and products API using database schema.',
                 'history':[{'summary':'Thiết kế cấu trúc dữ liệu và phân chia công việc '*20}]*3,
                 '_phase':'work','_position':'api'}
        with patch.object(app,'remote',return_value=self.response({'summary':'ok','files':[],'remaining_task':''})) as mock:
            result,_=team.request('Groq','Return JSON.',context,app.remote)
        payload=mock.call_args.args[3]
        sent=json.loads(payload['messages'][1]['content'])
        self.assertEqual(sent['files'],files)
        self.assertLessEqual(team.groq_reservation(payload),8000)
        self.assertEqual(context['files'],files)
        self.assertEqual(set(result['_liencode_scope']['included']),set(files))
    def test_strict_schema_is_server_owned_and_reserved(self):
        self.connect()
        context={'goal':'Build','files':{},'_phase':'work'}
        out={'summary':'ok','files':[{'path':'module.py','content':'print(1)'}],'remaining_task':''}
        with patch.object(app,'remote',return_value=self.response(out)) as mock:
            team.request('Groq','Return JSON.',context,app.remote)
        payload=mock.call_args.args[3]
        fmt=payload['response_format']
        self.assertEqual(fmt['type'],'json_schema')
        self.assertTrue(fmt['json_schema']['strict'])
        self.assertEqual(set(fmt['json_schema']['schema']['required']),{'summary','files','remaining_task'})
        self.assertGreater(team.groq_schema_budget(fmt),0)
        self.assertLessEqual(team.groq_reservation(payload),8000)
        payload['response_format']={'type':'json_schema','json_schema':{'name':'arbitrary','strict':True,'schema':{}}}
        with self.assertRaises(ValueError):team.groq_reservation(payload)
    def test_all_strict_schemas_require_every_object_field(self):
        def check(schema):
            if schema.get('type')=='object':
                self.assertFalse(schema['additionalProperties'])
                self.assertEqual(set(schema['required']),set(schema['properties']))
                for part in schema['properties'].values():check(part)
            elif schema.get('type')=='array':check(schema['items'])
        for phase in team.GROQ_SCHEMA_PHASES:
            check(team.groq_format(phase)['json_schema']['schema'])
    def test_large_project_scope_and_no_blind_overwrite(self):
        self.connect()
        source={'huge.js':'x'*20000,'api.py':'print("api")'}
        context={'files':source,'task':'Improve API','_phase':'work'}
        with patch.object(app,'remote',return_value=self.response({'summary':'new module','files':[{'path':'new.py','content':'print(1)'}]})) as remote:
            result,_=team.request('Groq','Return JSON.',context,app.remote)
        sent=json.loads(remote.call_args.args[3]['messages'][1]['content'])
        self.assertEqual(sent['files'],{'api.py':source['api.py']})
        self.assertIn('huge.js',sent['source_scope']['omitted_paths'])
        self.assertIn('huge.js',result['_liencode_scope']['omitted'])
        self.assertEqual(context['files'],source)
        with patch.object(app,'remote',return_value=self.response({'summary':'unsafe update','files':[{'path':'huge.js','content':'truncated'}]})):
            with self.assertRaises(team.GroqOutputError):team.request('Groq','Return JSON.',context,app.remote)
    def test_huge_goal_blocked_before_network(self):
        self.connect()
        with patch.object(app,'remote') as remote:
            with self.assertRaises(ValueError):team.request('Groq','Return JSON.',{'goal':'ẹ'*20000,'files':{}},app.remote)
            remote.assert_not_called()
    def test_success_reconciles_actual_token_usage(self):
        self.connect()
        payload=self.payload()
        reserved=team.groq_reservation(payload)
        with patch.object(app,'urlopen',return_value=io.BytesIO(json.dumps(self.response({'summary':'ok'},101)).encode())):
            app.remote(team.URL['Groq'],self.key,'POST',payload)
        with app.db() as c:
            self.assertEqual(c.execute('SELECT tokens FROM liencode_groq_usage').fetchone()[0],101)
        self.assertGreater(reserved,101)
    def test_partial_worker_continues_same_role_and_keeps_files(self):
        self.connect()
        p=app.new_project('Team','Build shop',30,use_team=True,demo=False)
        p['team'].update(phase='work',group={'group':'backend','task':'Backend'},queue=[{'role':'api','task':'Build auth and products'},{'role':'logic','task':'Business logic'}])
        p.update(status='queued',steps=3,files={'database/init.sql':'CREATE TABLE users(id INT);'})
        app.save(p)
        out={'summary':'Auth done','files':[{'path':'api/auth.py','content':'AUTH = True'}],'remaining_task':'Implement products route'}
        with patch.object(app,'remote',return_value=self.response(out)):app.run_one(p['id'])
        p=app.load(p['id'])
        self.assertEqual(p['steps'],4)
        self.assertEqual(p['team']['queue'][0],{'role':'api','task':'Implement products route'})
        self.assertIn('database/init.sql',p['files'])
        self.assertIn('api/auth.py',p['files'])
    def test_audit_scans_multiple_batches(self):
        self.connect()
        p=app.new_project('Audit','Build',21,use_team=True,demo=False)
        p['team']['phase']='audit'
        p.update(status='queued',files={'a.py':'# a\n'*1200,'b.py':'# b\n'*1200});app.save(p)
        result={'summary':'reviewed this batch','checks':{k:('untested' if k=='runtime' else 'pass') for k in team.AUDIT_CHECKS},'findings':[]}
        for i in range(2):
            with patch.object(app,'remote',return_value=self.response(result)):app.run_one(p['id'])
            p=app.load(p['id'])
            if i==0:
                self.assertEqual(p['team']['audit']['verdict'],'in_progress')
                self.assertEqual(len(p['team']['audit']['coverage']['remaining']),1)
                self.assertEqual(p['status'],'queued')
        self.assertEqual(p['status'],'done')
        self.assertEqual(p['team']['audit']['verdict'],'static_reviewed')
        self.assertEqual(set(p['team']['audit']['coverage']['reviewed']),{'a.py','b.py'})
    def test_oversized_audit_is_never_full_pass(self):
        self.connect()
        p=app.new_project('Audit','Build',21,use_team=True,demo=False)
        p['team']['phase']='audit';p.update(status='queued',files={'huge.py':'x'*20000});app.save(p)
        result={'summary':'reviewed excerpt','checks':{k:('untested' if k=='runtime' else 'pass') for k in team.AUDIT_CHECKS},'findings':[]}
        with patch.object(app,'remote',return_value=self.response(result)):app.run_one(p['id'])
        p=app.load(p['id'])
        self.assertEqual(p['team']['audit']['verdict'],'partial_reviewed')
        self.assertEqual(p['team']['audit']['coverage']['partial'],['huge.py'])
        self.assertNotIn('pass',p['team']['audit']['checks'].values())
    def test_retry_failures_not_reset_by_local_wait(self):
        p=app.new_project('Solo','Build',3,demo=False);p.update(status='queued',failures=2);app.save(p)
        def wait(p):raise app.RemoteError(429,'groq_minute_limit',61)
        app.run_one(p['id'],wait)
        p=app.load(p['id'])
        self.assertEqual(p['failures'],2)
        p.update(status='queued',retry_at=0);app.save(p)
        def malformed(p):raise team.GroqOutputError('bad output')
        app.run_one(p['id'],malformed)
        p=app.load(p['id'])
        self.assertEqual((p['status'],p['failures']),('retry',3))
        p.update(status='queued',retry_at=0);app.save(p)
        app.run_one(p['id'],malformed)
        self.assertEqual(app.load(p['id'])['status'],'error')
    def test_quota_daily_attempts_and_token_cap(self):
        self.connect()
        p=self.payload()
        with patch.object(team,'GROQ_RPD',2),patch.object(app,'free_usage_day',return_value=('2026-12-24',3600)),patch.object(app,'urlopen',side_effect=lambda *a,**k:io.BytesIO(b'{}')) as network:
            for _ in range(2):app.remote(team.URL['Groq'],self.key,'POST',p)
            with self.assertRaises(app.RemoteError) as err:app.remote(team.URL['Groq'],self.key,'POST',p)
            self.assertEqual(err.exception.code,'groq_daily_limit')
            self.assertEqual(network.call_count,2)
        with patch.object(app,'free_usage_day',return_value=('2026-12-25',3600)),patch.object(team,'GROQ_TPD',1500):
            app.reserve_groq_request(1000)
            with self.assertRaises(app.RemoteError) as err:app.reserve_groq_request(1000)
            self.assertEqual(err.exception.code,'groq_daily_limit')
    def test_rolling_token_limit_and_reset(self):
        with patch.object(app.time,'time',return_value=1000):
            app.reserve_groq_request(5000)
            with self.assertRaises(app.RemoteError) as err:app.reserve_groq_request(4000)
            self.assertEqual(err.exception.code,'groq_minute_limit')
        with patch.object(app.time,'time',return_value=1061):
            app.reserve_groq_request(4000)
    def test_team_defaults_and_all_17_roles(self):
        self.connect()
        p=app.new_project('Team','Build',21,use_team=True,demo=False)
        self.assertEqual(set(p['team']['assignments'].values()),{'Groq'})
        p['status']='queued';app.save(p)
        for _ in range(21):
            current=app.load(p['id'])
            out=team.simulate_hierarchy(current['team'])
            with patch.object(team,'request',return_value=(out,7)) as req:
                app.run_one(p['id'])
                self.assertEqual(req.call_args.args[0],'Groq')
        p=app.load(p['id'])
        self.assertEqual((p['status'],p['steps'],p['tokens']),('done',21,147))
        self.assertEqual(len({x['position'] for x in p['team']['history']}),17)
    def test_solo_defaults_and_paid_rejected(self):
        self.connect()
        solo=app.new_project('Solo','Build',3,demo=False)
        self.assertEqual(solo['provider'],'Groq')
        with patch.object(team,'request',return_value=({'summary':'ok','next':'','done':True,'files':[]},10)) as req:
            app.ai_step(solo)
            self.assertEqual(req.call_args.args[0],'Groq')
        with self.assertRaises(ValueError):app.new_project('Paid','Build',3,demo=False,provider='OpenAI')
        self.assertEqual(app.new_project('Alternative','Build',3,demo=False,provider='OpenRouter')['provider'],'OpenRouter')
    def test_checkpoint_kept_at_daily_and_minute_limit(self):
        for code in ('groq_daily_limit','groq_minute_limit'):
            p=app.new_project('Solo','Build',3,demo=False)
            p.update(status='queued',files={'x.txt':'original'},steps=1)
            app.save(p)
            def fail(p):raise app.RemoteError(429,code,61)
            app.run_one(p['id'],fail)
            p=app.load(p['id'])
            self.assertEqual((p['status'],p['steps'],p['files'],p['failures']),('retry',1,{'x.txt':'original'},0))
            self.assertGreater(p['retry_at'],0)
    def test_incomplete_response_does_not_write_code(self):
        self.connect()
        p=app.new_project('Solo','Build',3,demo=False);p.update(status='queued',files={'x.txt':'original'},steps=1)
        app.save(p)
        with patch.object(app,'remote',return_value={'choices':[{'finish_reason':'length','message':{'content':'{"files": []}'}}]}):
            app.run_one(p['id'])
        p=app.load(p['id'])
        self.assertEqual((p['status'],p['steps'],p['files']),('retry',1,{'x.txt':'original'}))
