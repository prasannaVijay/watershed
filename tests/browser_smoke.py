"""Optional end-to-end check against the served or exported atlas."""
import os
import re
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.environ.get('WATERSHED_CHROMIUM') or None,
        args=['--no-sandbox'])
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.goto(os.environ.get('WATERSHED_URL', 'http://127.0.0.1:8000/web/'), wait_until='networkidle')
    page.wait_for_selector('.detail')

    def check_sources():
        for selector in ('#source1', '#source2', '#source3', '#map-source', '#side-source'):
            link = page.locator(selector + ' a').first
            assert link.inner_text() == 'source'
            assert link.get_attribute('href').startswith('https://www.federalreserve.gov/')

    def check_edges():
        assert page.locator('#focus-graph').is_visible()
        amounts = page.locator('.relationship-edge .edge-amount')
        assert amounts.count() > 0
        for amount in amounts.all():
            assert re.fullmatch(r'−?\$\d+\.\d[KMBT]?', amount.inner_text())
        assert page.locator('.relationship-edge a.source-link').count() == amounts.count()
        # Exact signed sums of all selected instrument observations by ordered pair.
        assert page.evaluate("""() => [...document.querySelectorAll('.relationship-edge .edge-amount')].every(a => {
          const {peer,direction,value}=a.dataset;
          const expected=selectClaims().filter(e=>direction==='out'?e.from_id===state.focus&&e.to_id===peer:e.to_id===state.focus&&e.from_id===peer).reduce((sum,e)=>sum+e.value,0);
          return Number(value)===expected && a.textContent===fmt(expected);
        })""")

    check_sources()
    page.locator('#drill').click()
    assert page.locator('#map-title').inner_text() == 'U.S. financial sectors'
    page.select_option('#sector', 'fwtw:15')
    assert 'Households' in page.locator('#map-title').inner_text()
    check_edges()
    page.locator('.relationship-edge .edge-amount').first.click()
    assert page.locator('#inspector').is_visible()
    assert page.locator('#inspector a.source-link').count() > 0
    page.select_option('#instrument', 'debt_securities')
    check_edges()
    page.select_option('#quarter', index=0)
    check_edges()
    page.set_viewport_size({'width': 390, 'height': 844})
    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
    page.locator('#row').click()
    assert 'Rest-of-world' in page.locator('#map-title').inner_text()
    check_edges()
    page.locator('[data-mode=flow]').click()
    assert 'Unavailable' in page.locator('#metric1').inner_text()
    check_sources()
    page.locator('[data-mode=revaluation]').click()
    assert 'Unavailable' in page.locator('#metric2').inner_text()
    check_sources()
    page.locator('[data-mode=wealth]').click()
    assert page.locator('.detail').count() == 5
    assert page.locator('.wealth-chart-row a.source-link').count() == 5
    check_sources()
    page.locator('.detail').first.click()
    assert page.locator('#inspector a.source-link').count() > 0
    page.locator('[data-mode=claim]').click()
    page.locator('#audit-toggle').click()
    assert page.locator('#audit-details').is_visible()
    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
    print('browser errors', errors)
    assert not errors
    browser.close()
