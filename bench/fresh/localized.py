"""Post-protocol supplementary check for localized browser forms missed by English submit detection."""
import json,asyncio,re
import discover
import key
async def one(b,t):
 ctx=await b.new_context(service_workers='block',accept_downloads=False,viewport=dict(width=1440,height=1040))
 try:
  await ctx.add_init_script(discover.GUARD)
  pg=await ctx.new_page()
  row=dict(t)
  row['originalMethod']=await discover.load(pg,t,row)
  row['buttonLabels']=await pg.evaluate("""()=>[...document.querySelectorAll('button,[role=button],[type=submit]')].filter(e=>e.getClientRects().length).map(e=>(e.innerText||e.value||'').trim().slice(0,128)).filter(Boolean)""")
  row['filePrompts']=await pg.evaluate("""()=>[...document.querySelectorAll('input[type=file]')].map(e=>[e.id,e.closest('.field-wrapper')?.innerText.slice(0,110)])""")
  return row
 finally:await ctx.close()
async def main():
 async with discover.async_playwright() as p:
  b=await p.chromium.launch(channel='chromium',headless=True)
  for t in discover.PANEL:
   if t['page_id'] in key.sys.argv[1:]:
    row=await one(b,t)
    print(row['page_id'],row['buttonLabels'],row['filePrompts'])
    discover.write(discover.TEMP/('extra-'+row['page_id']+'.json'),row)
  await b.close()
if __name__=='__main__':asyncio.run(main())

def sealFrench():
 row=key.read(discover.TEMP/'extra-FG020.json')
 assert row['originalMethod']=='unconfirmed'
 assert 'Envoyer ma candidature' in row['buttonLabels']
 row.update(status='application',localizedSubmitVisible=True,localizedSubmit='Envoyer ma candidature',supplement=True)
 expected={'first_name':'firstName','last_name':'lastName','preferred_name':'preferredName','phone':'phone','country':'countryPhone','email':'email'}
 overrides={f['uid']:expected[f['id']] for f in row['fields'] if f['id'] in expected}
 table=key.key(row,{'FG020':overrides})
 key.save(key.OUT/'localized.json',[row])
 key.save(key.HERE/'localized-key.json',{'FG020':table})
 print(key.hashfile(key.HERE/'localized-key.json'))
