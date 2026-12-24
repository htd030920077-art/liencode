import json, os, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
import app,team

class Group(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for ctx in (patch.object(app,'DB',Path(d.name)/'test.db'),patch.object(app,'PG',''),patch.object(app,'DEMO',True)):
            ctx.start();self.addCleanup(ctx.stop)
        self.p=app.new_project('Team','Build',14,'',True)
        self.p['status']='queued';app.save(self.p)
    def test_restart(self):
        with patch.object(app,'remote') as remote:
            for _ in range(14):app.run_one(self.p['id'])
            p=app.load(self.p['id'])
            remote.assert_not_called()
            self.assertEqual((p['status'],len(p['team']['history']),p['tokens']),('done',14,0))
            self.assertEqual(len({r['label'] for r in p['team']['history'][1:-1]}),12)
    def test_adapters(self):
        with patch.object(team,'PAID_API_ALLOWED',True),patch.dict(os.environ,{**{v+k:'fixture' for v in team.NAMES.values() for k in ('_API_KEY','_MODEL')},'OPENROUTER_MODEL':team.FREE_MODEL,'GROQ_API_KEY':'gsk_fixture','GROQ_MODEL':team.GROQ_MODEL,'GROQ_FREE_PLAN_CONFIRMED':'1'}):
            def fake(url,key,method,payload):
                raw=json.dumps({'summary':'OK','files':[]})
                if url==team.URL['OpenAI']:return dict(status='completed',output=[dict(type='message',content=[dict(type='output_text',text=raw)])])
                if url==team.URL['Claude']:return dict(stop_reason='end_turn',content=[dict(type='text',text=raw)])
                return dict(choices=[dict(finish_reason='stop',message=dict(content=raw))])
            for name in team.NAMES:self.assertEqual(team.request(name,'test',{},fake)[0]['summary'],'OK')
    def test_rework(self):
        p=self.p;p['team']=team.initial(False);p['team']['phase']='review'
        with patch.object(team,'available',return_value=dict.fromkeys(team.LEGACY_PROVIDERS,True)),patch.object(team,'request',return_value=({'summary':'fix','tasks':[{'role':'api','task':'fix'}]},2)):
            out,_=team.advance(p,False,None)
            self.assertEqual(out['team']['phase'],'work')
            self.assertFalse(out['done'])
    def test_unknown(self):
        with self.assertRaises(ValueError):team.validate([{'role':'bogus','task':'bad'}])
    def test_mode_change(self):
        with self.assertRaises(ValueError):team.advance(self.p,False,None)
