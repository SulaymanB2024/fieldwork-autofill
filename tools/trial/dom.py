from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch();g=b.new_page()
    g.goto('https://job-boards.greenhouse.io/embed/job_app?for=robinhood&token=8417835');g.wait_for_selector('#school--0',state='attached',timeout=60000);g.wait_for_timeout(3000)
    print(g.evaluate("""()=>{let e=document.querySelector('#school--0'),o=[];while(e&&e.tagName!=='BODY'){const h=[...e.children].filter(c=>/^(H\\d|LEGEND|LABEL|P)$/.test(c.tagName)||/title|header/i.test(c.className)).map(c=>c.tagName+'.'+c.className+':'+c.innerText.slice(0,40));o.push(e.tagName+' id='+e.id+' class='+e.className+' role='+(e.getAttribute('role')||'')+' aria='+[...e.attributes].filter(a=>a.name.startsWith('aria')||a.name.startsWith('data')).map(a=>a.name+'='+a.value)+' '+JSON.stringify(h));e=e.parentElement}return o.join('\\n')}"""))
