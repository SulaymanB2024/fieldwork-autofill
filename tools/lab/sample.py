"""Collect real application questions from public job boards. Reads only; sends nothing, opens no accounts.
python tools/lab/sample.py            fetch (cached) and rebuild questions.jsonl
python tools/lab/sample.py --cached   rebuild from what is already saved
One request at a time per site with a pause. A 403 or 429 stops that site for this run."""
import hashlib, html, json, re, subprocess, sys, threading, time
from pathlib import Path

TREE = Path(__file__).resolve().parents[2]
MAIN = Path(subprocess.check_output(['git', '-C', str(TREE), 'rev-parse', '--path-format=absolute', '--git-common-dir'], text=True).strip()).parent
OUT = MAIN / '.runtime/lab/sample'
RAW = OUT / 'raw'
RAW.mkdir(parents=True, exist_ok=True)
JOBS = 3
SLUGS = {
 'greenhouse': '''stripe figma robinhood brex sofi affirm duolingo databricks airbnb coinbase lyft pinterest cloudflare datadog reddit discord dropbox asana
   instacart roblox twitch gusto mongodb elastic okta twilio hubspot squarespace chime toast flexport samsara verkada anduril spacex scaleai anthropic
   vercel gitlab janestreet drweng imc jumptrading point72 akunacapital oldmissioncapital tripadvisor wayfair sonyinteractiveentertainmentglobal
   epicgames riotgames nuro zoox waymo cruise fivetran airtable webflow carta marqeta betterment wealthfront nerdwallet peloton oscar
   khanacademy coursera udemy schonfeld57 thetradedesk doubleverify buzzfeed voxmedia axios theathletic nytimes cargurus klaviyo
   roku squareup block peloton grammarly calendly intercom amplitude mixpanel braze qualtrics ziprecruiter opendoor faire thumbtack nextdoor
   earnin upstart sigmacomputing newrelic pagerduty sumologic fastly digitalocean clear stubhub vimeo warbyparker glossier''',
 'lever': '''veeva waabi includedhealth palantir spotify plaid matchgroup zoox ro shieldai whoop aircall outreach gopuff netflix kraken binance
   mistral highspot metabase welocalize jobgether nium sonatype pattern attentive mindtickle fanatics wealthsimple levelai octoenergy sysdig
   tala trueml voleon belvederetrading ciandt secureframe finch hive lyrahealth anchorage neighbor
   jumpcloud weride zeta rover color brillio farfetch enveritas saronic allegiantair''',
 'ashby': '''ramp notion perplexity eightsleep linear openai cursor supabase posthog replit vanta deel elevenlabs cohere harvey sierra mercor
   modal watershed runway zapier benchling quora multiverse lemonade writer clickup persona baseten decagon abridge confluent substack airwallex
   kalshi suno plaid snowflake docker
   lovable granola clerk resend workos railway render langchain pinecone stytch vapi mintlify browserbase hightouch oneapp ashby''',
 'workable': '''huggingface blueground skroutz persado netdata kaizengaming plumguide learnworlds pmi-worldwide smartsheet zego orfium
   workable moosend viva-wallet advantageclubai sleek mindera tp-link-systems-inc rokt smart-working-solutions zone-it-solutions
   globaldev-group second-nature nortal lightsource truelogic marathon-digital keywords-intl1 leadtech''',
 'recruitee': '''bunq hostinger channable tellent vinted sendcloud backbase dept trengo wetransfer mews swapfiets
   greenpeace catawiki effectory leaseweb picnic hotjar framer lepaya temper otrium studocu oneday''',
}
EARLY = re.compile(r'\bintern\b|internship|new grad|graduate|early career|co-?op|entry|junior|associate|analyst|coordinator|assistant|trainee', re.I)
text = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(s or '')))).strip()


class Blocked(Exception):
    pass


def fetch(name, url, body=None):
    f = RAW / name
    if f.exists():
        return f.read_text()
    if '--cached' in sys.argv:
        return None
    tmp = f.with_suffix('.part')
    if tmp.exists():
        raise Blocked(f'{name} was refused before')  # a refusal is kept, so it is never asked again
    cmd = ['curl', '-s', '-L', '-m', '120', '-o', str(tmp), '-w', '%{http_code}']
    if body is not None:
        cmd += ['-X', 'POST', '-H', 'content-type: application/json', '-d', json.dumps(body)]
    got = subprocess.run(cmd + [url], capture_output=True, text=True)
    code = got.stdout if not got.returncode else 'cut off'
    time.sleep(0.35)
    if code in ('403', '429'):
        raise Blocked(f'{code} from {url[:80]}')
    if code != '200':
        tmp.unlink(missing_ok=True)
        return None
    tmp.rename(f)
    return f.read_text()


def pick(jobs, title):
    return sorted(jobs, key=lambda j: (not re.search(r'\bintern\b|internship', title(j), re.I), not EARLY.search(title(j))))[:JOBS]


def greenhouse(s):
    d = json.loads(fetch(f'gh-{s}.json', f'https://boards-api.greenhouse.io/v1/boards/{s}/jobs') or '{}')
    for j in pick(d.get('jobs', []), lambda j: j['title']):
        r = fetch(f'gh-{s}-{j["id"]}.json', f'https://boards-api.greenhouse.io/v1/boards/{s}/jobs/{j["id"]}?questions=true')
        if not r:
            continue
        r = json.loads(r); url = f'https://job-boards.greenhouse.io/embed/job_app?for={s}&token={j["id"]}'
        kinds = {'input_text': 'text', 'textarea': 'textarea', 'input_file': 'file', 'multi_value_single_select': 'select', 'multi_value_multi_select': 'multi'}
        groups = [('', r.get('questions') or []), ('', r.get('location_questions') or [])]
        for c in r.get('compliance') or []:
            groups.append(('Voluntary Self-Identification', c.get('questions') or []))
        for section, qs in groups:
            for q in qs:
                fs = [f for f in q['fields'] if f['type'] in kinds]
                if fs:
                    f = next((f for f in fs if f['type'] != 'textarea'), fs[0])
                    yield j['id'], j['title'], url, section, q['label'], text(q.get('description')), kinds[f['type']], q['required'], [v['label'] for v in f['values']]
        dem = r.get('demographic_questions') or {}
        for q in dem.get('questions') or []:
            yield j['id'], j['title'], url, text(dem.get('header')), q['label'], '', 'multi' if 'multi_select' in (q.get('type') or '') else 'select', q['required'], [o['label'] for o in q.get('answer_options') or []]


def lever(s):
    d = json.loads(fetch(f'lv-{s}.json', f'https://api.lever.co/v0/postings/{s}?mode=json') or '[]')
    for j in pick(d if isinstance(d, list) else [], lambda j: j['text']):
        url = j['applyUrl']
        h = fetch(f'lv-{s}-{j["id"]}.html', url)
        if not h:
            continue
        body = h[h.find('<form'):]
        for block in re.split(r'<li class="application-question|<div class="application-question|<div class="application-additional', body)[1:]:
            lab = re.search(r'class="application-label[^"]*"[^>]*>(.*?)</div>\s*(?:</div>)?\s*<', block, re.S) or re.search(r'class="application-label[^"]*"[^>]*>(.*?)</(?:div|label)>', block, re.S)
            if not lab:
                continue
            label = text(re.sub(r'<(?:select|textarea).*', '', lab[1], flags=re.S))
            req = '✱' in block[:3000] and '✱' in lab[0] + label or bool(re.search(r'<(?:input|select|textarea)[^>]*\brequired', block))
            label = label.replace('✱', '').strip()
            if '<select' in block:
                kind, opts = 'select', [text(o) for o in re.findall(r'<option[^>]*>(.*?)</option>', block, re.S)][1:80]
            elif 'type="radio"' in block or 'type="checkbox"' in block:
                kind = 'radio' if 'type="radio"' in block else 'multi'
                opts = [text(o) for o in re.findall(r'<span class="application-answer-alternative"[^>]*>(.*?)</span>', block, re.S)]
            elif '<textarea' in block:
                kind, opts = 'textarea', []
            elif 'type="file"' in block:
                kind, opts = 'file', []
            elif re.search(r'<input[^>]*type="(?:text|email)', block):
                kind, opts = 'text', []
            else:
                continue
            yield j['id'], j['text'], url, '', label, '', kind, req, opts


Q = '''query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) { jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) { id title applicationForm { id sections { title fieldEntries { id field isRequired descriptionHtml } } } surveyForms { id sections { title fieldEntries { id field isRequired descriptionHtml } } } } }'''


def ashby(s):
    d = json.loads(fetch(f'ab-{s}.json', f'https://api.ashbyhq.com/posting-api/job-board/{s}') or '{}')
    kinds = {'String': 'text', 'Email': 'text', 'Phone': 'text', 'LongText': 'textarea', 'File': 'file', 'Boolean': 'yesno', 'ValueSelect': 'radio', 'MultiValueSelect': 'multi',
             'Date': 'date', 'Number': 'text', 'Location': 'location', 'SocialLink': 'text', 'Score': 'radio'}
    for j in pick(d.get('jobs', []), lambda j: j['title']):
        r = fetch(f'ab-{s}-{j["id"]}.json', 'https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting',
                  {'operationName': 'ApiJobPosting', 'variables': {'organizationHostedJobsPageName': s, 'jobPostingId': j['id']}, 'query': Q})
        p = r and (json.loads(r).get('data') or {}).get('jobPosting')
        if not p:
            continue
        for form in [p['applicationForm'], *(p.get('surveyForms') or [])]:
            for sec in (form or {}).get('sections') or []:
                for e in sec['fieldEntries']:
                    f = e['field']
                    yield j['id'], j['title'], j['jobUrl'] + '/application', sec.get('title') or '', text(f['title']), text(e.get('descriptionHtml')), kinds.get(f['type'], f['type']), e['isRequired'], [text(v['label']) for v in f.get('selectableValues') or [] if not v.get('isArchived')]


def workable(s):
    d = json.loads(fetch(f'wk-{s}.json', f'https://apply.workable.com/api/v3/accounts/{s}/jobs', {'query': '', 'location': [], 'department': [], 'worktype': [], 'remote': []}) or '{}')
    kinds = {'email': 'text', 'phone': 'text', 'paragraph': 'textarea', 'boolean': 'yesno', 'dropdown': 'select', 'multiple': 'multi', 'complexity': 'text', 'numeric': 'text'}
    for j in pick(d.get('results', []), lambda j: j['title']):
        r = fetch(f'wk-{s}-{j["shortcode"]}.json', f'https://apply.workable.com/api/v1/jobs/{j["shortcode"]}/form')
        for sec in json.loads(r or '[]'):
            for f in sec['fields']:
                group = f.get('fields') if f['type'] == 'group' else None
                for x in group or [f]:
                    kind = kinds.get(x['type'], x['type'])
                    if x['type'] == 'multiple' and x.get('singleOption'):
                        kind = 'radio'
                    yield j['shortcode'], j['title'], f'https://apply.workable.com/{s}/j/{j["shortcode"]}/apply/', f.get('label') or '' if group else sec.get('name') or '', text(x.get('label')), text(x.get('helper')), kind, x['required'], [text(o.get('value') or o.get('body') or '') for o in x.get('options') or []]


def recruitee(s):
    d = json.loads(fetch(f'rc-{s}.json', f'https://{s}.recruitee.com/api/offers/') or '{}')
    kinds = {'string': 'text', 'text': 'textarea', 'single_choice': 'radio', 'multi_choice': 'multi', 'boolean': 'yesno', 'file': 'file', 'infobox': 'info', 'legal': 'multi', 'number': 'text', 'date': 'date', 'salary': 'text'}
    for j in pick(d.get('offers', []), lambda j: j['title']):
        base = [('Full name', 'text', True, []), ('Email', 'text', True, [])]
        for key, label, kind in (('options_phone', 'Phone number', 'text'), ('options_cv', 'CV or resume', 'file'), ('options_cover_letter', 'Cover letter', 'file')):
            if j.get(key) in ('required', 'optional'):
                base.append((label, kind, j[key] == 'required', []))
        for q in j.get('open_questions') or []:
            base.append((text(q['body']), kinds.get(q['kind'], q['kind']), q['required'], [text(o.get('body')) for o in q.get('open_question_options') or []]))
        for label, kind, req, opts in base:
            yield j['id'], j['title'], j['careers_apply_url'], '', label, '', kind, req, opts


def run(system, rows, log):
    for s in SLUGS[system].split():
        try:
            got = [dict(zip(('job', 'title', 'url', 'section', 'label', 'help', 'type', 'required', 'options'), r)) for r in globals()[system](s)]
        except Blocked as e:
            log.append(f'{system}: stopped, {e}')
            return
        except Exception as e:
            log.append(f'{system}/{s}: {type(e).__name__} {e}')
            continue
        # Employers, not questions, are split. An unseen employer shares nothing with tuning.
        split = 'unseen' if int(hashlib.sha256(f'{system}/{s}'.encode()).hexdigest(), 16) % 5 < 2 else 'tune'
        for g in got:
            if g['label'] and g['type'] not in ('info', 'Score'):
                rows.append({'system': system, 'employer': s, 'split': split, **g, 'job': str(g['job'])})


if __name__ == '__main__':
    rows, log = [], []
    ts = [threading.Thread(target=run, args=(s, rows, log)) for s in SLUGS]
    [t.start() for t in ts]; [t.join() for t in ts]
    rows.sort(key=lambda r: (r['system'], r['employer'], r['job']))
    (OUT / 'questions.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    print('\n'.join(log[:20]))
    for s in SLUGS:
        r = [x for x in rows if x['system'] == s]
        print(f"{s:11} employers {len({x['employer'] for x in r}):3}  jobs {len({x['job'] for x in r}):4}  questions {len(r):5}  distinct {len({x['label'].lower() for x in r}):5}  unseen {sum(x['split']=='unseen' for x in r)}")
