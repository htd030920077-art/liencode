import json,tempfile,unittest,os
from pathlib import Path
from unittest.mock import patch
import app,team,vault

class Connections(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        for ctx in (patch.object(app,'DB',Path(d.name)/'demo.sqlite'),patch.object(app,'PG',''),patch.object(app,'PASSWORD','fixture-server-password-very-long'),patch.object(team,'STORED',{}),patch.object(team,'PAID_API_ALLOWED',True)):
            ctx.start();self.addCleanup(ctx.stop)
    def test_vault(self):
        secret='fixture-secret-not-for-network'
        info=app.save_provider(dict(provider='Qwen',key=secret,model='qwen-coder'))
        self.assertTrue(info['Qwen']['configured']);self.assertNotIn(secret,str(info))
        with app.db() as c: sealed=c.execute('SELECT sealed FROM liencode_settings').fetchone()[0]
        self.assertNotIn(secret,sealed)
        with self.assertRaises(ValueError):vault.decrypt(sealed,'different-server-password')
        team.STORED={};app.load_vault()
        self.assertEqual(team.settings('Qwen'),(secret,'qwen-coder'))
        app.save_provider(dict(provider='Qwen',key='',model='qwen-other'))
        self.assertEqual(team.settings('Qwen'),(secret,'qwen-other'))
        app.save_provider(dict(provider='Qwen',remove=True))
        self.assertFalse(team.available()['Qwen'])
    def test_queued_lock(self):
        p=app.new_project('Test','Demo',1,demo=True);p['status']='queued';app.save(p)
        with self.assertRaises(ValueError):app.save_provider(dict(provider='OpenAI',key='fixture-not-real',model='model'))
    def test_hierarchy(self):
        p=app.new_project('Group','Demo',21,'',True,True,team.DEFAULTS);p['status']='queued';app.save(p)
        with patch.object(app,'remote',side_effect=AssertionError):
            for _ in range(21): app.run_one(p['id'])
        p=app.load(p['id']);self.assertEqual((p['status'],p['steps'],p['tokens']),('done',21,0))
        self.assertEqual(len(set(r['position'] for r in p['team']['history'])),17)
        self.assertEqual(p['team']['audit']['runtime'],'untested')
    def test_audit_returns(self):
        p=app.new_project('Group','Demo',21,'',True,False,team.DEFAULTS);p['team']['phase']='audit'
        payload={'summary':'missing','checks':{k:'fail' if k=='logic' else 'pass' for k in team.AUDIT_CHECKS},'findings':[dict(severity='high',path='index.html',evidence='broken',fix='fix',test='check')]}
        with patch.object(team,'available',return_value={'OpenAI':True}),patch.object(team,'request',return_value=(payload,42)):
            out,_=team.advance(p,False,None)
        self.assertEqual(out['team']['phase'],'plan');self.assertFalse(out['done'])
        self.assertEqual(out['team']['audit']['verdict'],'needs_fixes')
    def test_single_provider(self):
        a={k:'Qwen' for k in team.POSITIONS}
        t=team.initial(False,a)
        self.assertEqual(team.required(t),{'Qwen'})
        p=app.new_project('Group','Demo',25,'',True,False,a)
        with patch.object(team,'available',return_value={'Qwen':True}),patch.object(team,'request',return_value=({'summary':'plan','groups':[{'group':'backend','task':'write'}]},9)) as req:
            out,_=team.advance(p,False,None)
        self.assertEqual(req.call_args.args[0],'Qwen');self.assertEqual(out['team']['phase'],'lead_plan')
    def test_invalid_review(self):
        with self.assertRaises(ValueError):team.validate_audit({'checks':{k:'fail' for k in team.AUDIT_CHECKS},'findings':[]})
