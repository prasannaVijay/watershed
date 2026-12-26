import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ.get('WATERSHED_CHROMIUM') or None,args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1440,'height':1000})
 errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
 page.goto(os.environ.get('WATERSHED_URL','http://127.0.0.1:8000/web/'),wait_until='networkidle')
 page.wait_for_selector('.detail')
 print('metrics',page.locator('.metrics').inner_text())
 # Optional screenshot: page.screenshot(path='watershed-desktop.png',full_page=True)
 page.locator('#drill').click();assert page.locator('#map-title').inner_text()=='U.S. financial sectors'
 page.select_option('#sector','fwtw:15');assert 'Households' in page.locator('#map-title').inner_text()
 page.locator('.detail').first.click();assert page.locator('#inspector').is_visible()
 page.locator('#row').click();assert 'Rest-of-world' in page.locator('#map-title').inner_text()
 page.locator('[data-mode=flow]').click();assert 'Unavailable' in page.locator('#metric1').inner_text()
 page.locator('[data-mode=revaluation]').click();assert 'Unavailable' in page.locator('#metric2').inner_text()
 page.locator('[data-mode=wealth]').click();assert page.locator('.detail').count()==5
 page.locator('[data-mode=claim]').click();page.select_option('#instrument','debt_securities');assert page.locator('.detail').count()>0
 page.select_option('#quarter',index=0);assert page.locator('.detail').count()>0
 page.locator('#audit-toggle').click();assert page.locator('#audit-details').is_visible()
 page.set_viewport_size({'width':390,'height':844})
 assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
 print('browser errors',errors);assert not errors
 browser.close()
