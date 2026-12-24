"""Offline safety and scheduling tests. No real API calls."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError

import app, team

class OpenRouterFree(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for ctx in (
            patch.object(app,'DB',Path(tmp.name)/'test.sqlite'),
            patch.object(app,'PG',''),
            patch.object(app,'PASSWORD','test-password-for-vault-1234'),
            patch.object(team,'STORED',{}),
            patch.object(team,'PAID_API_ALLOWED',False),
        ):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.key='fixture-openrouter-not-real'

    def connect(self):
        return app.save_provider({'provider':'OpenRouter','model':team.FREE_MODEL,'key':self.key})

    def test_config_preserves_other_keys_and_no_plaintext(self):
        app.save_provider({'provider':'Claude','model':'fixture','key':'fixture-claude-secret'})
        result=self.connect()
        self.assertTrue(result['Claude']['configured'])
        self.assertTrue(result['OpenRouter']['configured'])
        self.assertNotIn(self.key,str(result))
        team.STORED={}
        app.load_vault()
        self.assertEqual(team.settings('OpenRouter'),(self.key,team.FREE_MODEL))

    def test_blocks_paid_and_alias_models_before_storage(self):
        for model in ('qwen/qwen3.8-27b','openrouter/free','openrouter/auto','qwen/qwen3.8-27b:free:online','qwen//x:free','x:free','qwen/x:paid'):
            with self.subTest(model=model),self.assertRaises(ValueError):
                app.save_provider({'provider':'OpenRouter','model':model,'key':self.key})
        self.assertNotIn('OpenRouter',team.STORED)

    def test_adapter_enforces_price_ceiling_no_fallback(self):
        self.connect()
        with patch.object(app,'remote',return_value={'choices':[{'finish_reason':'stop','message':{'content':'{"summary":"ok"}'}}],'usage':{'total_tokens':12}}) as mock:
            out,tokens=team.request('OpenRouter','test',{},app.remote)
            self.assertEqual((out,tokens),({'summary':'ok'},12))
        url,key,method,payload=mock.call_args.args
        self.assertEqual((url,key,method),(team.URL['OpenRouter'],self.key,'POST'))
        self.assertEqual(payload['model'],team.FREE_MODEL)
        self.assertEqual(payload['provider'],{'allow_fallbacks':False,'max_price':{'prompt':0,'completion':0,'request':0,'image':0}})
        self.assertFalse({'models','route','tools','plugins'} & payload.keys())

    def test_runtime_blocks_paid_even_with_existing_credentials(self):
        self.connect()
        team.STORED['OpenAI']=['fixture-openai','paid-model']
        with patch.object(app,'urlopen') as network:
            with self.assertRaises(ValueError): team.request('OpenAI','test',{},app.remote)
            with self.assertRaises(ValueError): app.remote(team.URL['OpenAI'],'fixture-openai','POST',{'model':'paid-model'})
            with self.assertRaises(ValueError): app.remote(team.URL['OpenRouter'],self.key,'POST',{'model':'qwen/paid'})
            with self.assertRaises(ValueError): app.remote(team.URL['OpenRouter'],self.key,'POST',{'model':team.FREE_MODEL})
            with self.assertRaises(ValueError): app.new_project('Paid','Reject',2,use_team=True,demo=False,assignments=team.DEFAULTS)
            network.assert_not_called()

    def test_paid_model_from_env_vault_cannot_bypass_guard(self):
        team.STORED['OpenRouter']=[self.key,'qwen/paid-model']
        self.assertFalse(team.available()['OpenRouter'])
        self.assertFalse(app.provider_info()['OpenRouter']['configured'])
        with patch.object(app,'remote') as remote:
            with self.assertRaises(ValueError): team.request('OpenRouter','test',{},remote)
            remote.assert_not_called()

    def test_free_team_and_solo_defaults(self):
        group=app.new_project('Team','Build',21,use_team=True,demo=False,assignments=team.free_assignments('OpenRouter'))
        solo=app.new_project('Solo','Build',3,demo=False,provider='OpenRouter')
        self.assertEqual(set(group['team']['assignments'].values()),{'OpenRouter'})
        self.assertEqual(len(group['team']['assignments']),17)
        self.assertEqual(solo['provider'],'OpenRouter')
        self.connect()
        with patch.object(team,'request',return_value=({'summary':'work','next':'done','done':True,'files':[]},15)) as mock:
            p=app.ai_step(solo)
            self.assertEqual(p[1],15)
            self.assertEqual(mock.call_args.args[0],'OpenRouter')

    def test_21_steps_all_17_positions_use_openrouter(self):
        self.connect()
        p=app.new_project('Free team','Build',21,use_team=True,demo=False,assignments=team.free_assignments('OpenRouter'))
        p['status']='queued';app.save(p)
        for _ in range(21):
            current=app.load(p['id'])
            response=team.simulate_hierarchy(current['team'])
            with patch.object(team,'request',return_value=(response,5)) as req:
                app.run_one(p['id'])
                self.assertEqual(req.call_args.args[0],'OpenRouter')
        p=app.load(p['id'])
        self.assertEqual((p['status'],p['steps'],p['tokens']),('done',21,105))
        self.assertEqual(len({x['position'] for x in p['team']['history']}),17)

    def test_day_cap_persists_and_resets(self):
        with patch.object(app,'FREE_DAILY_LIMIT',2),patch.object(app,'free_usage_day',return_value=('2026-12-24',3600)):
            app.reserve_free_request()
            app.reserve_free_request()
            with self.assertRaises(app.RemoteError) as exc:app.reserve_free_request()
            self.assertEqual(exc.exception.code,'free_daily_limit')
        with patch.object(app,'free_usage_day',return_value=('2026-12-25',3600)):
            app.reserve_free_request()

    def test_http_boundary_counts_attempt_and_blocks_extra_models(self):
        guard={'allow_fallbacks':False,'max_price':{'prompt':0,'completion':0,'request':0,'image':0}}
        payload={'model':team.FREE_MODEL,'provider':guard,'messages':[]}
        with patch.object(app,'FREE_DAILY_LIMIT',1),patch.object(app,'urlopen',return_value=__import__('io').BytesIO(b'{}')) as network:
            with self.assertRaises(ValueError): app.remote(team.URL['OpenRouter'],self.key,'POST',dict(payload,models=['paid']))
            network.assert_not_called()
            self.assertEqual(app.remote(team.URL['OpenRouter'],self.key,'POST',payload),{})
            with self.assertRaises(app.RemoteError): app.remote(team.URL['OpenRouter'],self.key,'POST',payload)
            self.assertEqual(network.call_count,1)

    def test_checkpoint_kept_at_daily_limit(self):
        p=app.new_project('Free','Build',3,demo=False)
        p.update(status='queued',files={'index.html':'original'},steps=1)
        app.save(p)
        def fail(p):raise app.RemoteError(429,'free_daily_limit',3600)
        app.run_one(p['id'],fail)
        p=app.load(p['id'])
        self.assertEqual((p['status'],p['steps'],p['files'],p['failures']),('retry',1,{'index.html':'original'},0))
        self.assertGreater(p['retry_at'],0)

    def test_start_endpoint_rejects_existing_paid_team(self):
        p=app.new_project('Old','Build',21,use_team=True,demo=True,assignments=team.DEFAULTS)
        p.update(demo=False);p['team']['demo']=False;app.save(p)
        server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            req=Request(f'http://127.0.0.1:{server.server_port}/api/projects/{p["id"]}/start',
                data=json.dumps({'authorize_api':True}).encode(),
                headers={'Authorization':'Bearer '+app.PASSWORD,'Content-Type':'application/json'})
            with self.assertRaises(HTTPError) as exc:urlopen(req)
            self.assertEqual(exc.exception.code,400)
            self.assertEqual(app.load(p['id'])['status'],'ready')
        finally:
            server.shutdown();server.server_close();thread.join()
