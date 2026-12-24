"""Run with CHROMIUM_PATH=/usr/bin/chromium python test_openrouter_browser.py; local offline smoke test."""
import os, tempfile, threading
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import app, team

with tempfile.TemporaryDirectory() as tmp, patch.object(app,'DB',Path(tmp)/'test.sqlite'), patch.object(app,'PG',''), patch.object(app,'PASSWORD','local-test-password-123456'), patch.object(team,'STORED',{}), patch.object(team,'PAID_API_ALLOWED',False):
    server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=1)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('dialog',lambda dialog:dialog.accept())
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.locator('#password').fill(app.PASSWORD)
            page.locator('#loginForm button').click()
            page.locator('#toggleConnections').click()
            page.locator('#provider').select_option('OpenRouter')
            assert page.locator('#providerModel').input_value()==team.FREE_MODEL
            page.locator('#providerKey').fill('fixture-no-real-api-key')
            page.locator('#providerModel').fill('qwen/model-paid')
            page.locator('#providerForm button.primary').click()
            page.wait_for_function("document.querySelector('#notice').textContent.includes(':free')")
            page.locator('#providerModel').fill(team.FREE_MODEL)
            page.locator('#providerForm button.primary').click()
            page.wait_for_function("document.querySelector('#connectionSummary').textContent.startsWith('1 / 6')")
            page.locator('#newBtn').click()
            page.locator('#name').fill('Free project')
            page.locator('#goal').fill('Build a tiny demo website')
            page.locator('#runMode').select_option('live')
            choices=page.locator('#assignments select')
            assert choices.count()==17
            assert choices.evaluate_all("(inputs)=>inputs.every(x=>!x.disabled&&x.value==='Groq'&&[...x.options].filter(o=>!o.disabled).map(o=>o.value).sort().join()==='Groq,OpenRouter')")
            page.locator('#allProvider').select_option('OpenRouter')
            page.locator('#assignAll').click()
            assert choices.evaluate_all("(inputs)=>inputs.every(x=>x.value==='OpenRouter')")
            page.locator('#createForm button.primary').click()
            page.locator('#projectTitle').wait_for()
            page.locator('#start').click()
            page.wait_for_function("document.querySelector('#status').textContent==='Chờ xử lý'")
            pid=app.all_projects()[0]['id']
            for _ in range(21):
                current=app.load(pid)
                response=team.simulate_hierarchy(current['team'])
                with patch.object(team,'request',return_value=(response,5)) as req:
                    app.run_one(pid)
                    assert req.call_args.args[0]=='OpenRouter'
            final=app.load(pid)
            assert final['status']=='done' and final['steps']==21 and len(set(x['position'] for x in final['team']['history']))==17
            page.wait_for_function("document.querySelector('#stepCount').textContent==='21 / 21'",timeout=12000)
            assert not errors,errors
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
print('OpenRouter free mobile smoke test: PASS (mocked AI, 17 roles, 21 steps)')
