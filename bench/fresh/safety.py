"""Targeted regression only, independent of the full 0.2.1 study."""
import asyncio, sys
import release as r
IDS=('FA011','FA013','FG014','FG018','FG020','FL016','FL033','FG022')
if __name__=='__main__':
    r.PANEL=[t for t in r.PANEL if t['page_id'] in IDS]
    assert len(r.PANEL)==len(IDS)
    before=r.dump
    def annotate(path,data):
        if path.name=='lock.json':
            data.update(experiment='0.2.3 focused safety and interpretation regression only',selection=list(IDS),followup_sha256=r.sha((r.HERE/'followup.py').read_bytes()))
            data.pop('baseline_ids',None)
        before(path,data)
    r.dump=annotate
    sys.argv=[sys.argv[0],sys.argv[1] if len(sys.argv)>1 else 'safety','--jobs','1']
    asyncio.run(r.main())
