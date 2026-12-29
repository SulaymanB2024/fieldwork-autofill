"""Write the synthetic fixtures and their expected answers. No vendor text or branding.

python -B bench/ats/build.py     rewrites bench/ats/fixtures/*.html and bench/ats/expected.json

*_entry pages copy the markup of a public screen seen on 2026-12-29 (label wiring,
control types, ids, shadow roots). *_application pages could not be seen: every real
one is behind an account or a verified identity. They reuse the vendor's markup idiom
with one assumed list of internship questions. Expected answers come from
bench/fresh/profile.json. LEAVE means a careful autofill must not touch the control.
"""
from pathlib import Path
import html, json

HERE = Path(__file__).resolve().parent
P = json.loads((HERE.parent / 'fresh' / 'profile.json').read_text())
LEAVE = None
E = html.escape
COUNTRIES = ['Argentina', 'Australia', 'Brazil', 'Canada', 'France', 'Germany', 'India', 'Japan', 'Mexico',
             'United Kingdom', 'United States']
STATES = ['California', 'Illinois', 'Massachusetts', 'New York', 'Texas', 'Washington']
MONTHS = 'January February March April May June July August September October November December'.split()
YEARS = [str(y) for y in range(2025, 2032)]
PHONE = 'phone:' + P['phone']
VOLUNTARY = ['Yes', 'No', 'I prefer not to answer']

# key, label, type, expected, options
QUESTIONS = [
    ('first', 'First Name', 'text', P['firstName'], None),
    ('last', 'Last Name', 'text', P['lastName'], None),
    ('preferred', 'Preferred Name', 'text', P['preferredName'], None),
    ('email', 'Email Address', 'email', P['email'], None),
    ('phone', 'Phone Number', 'tel', PHONE, None),
    ('address', 'Address Line 1', 'text', P['address'], None),
    ('city', 'City', 'text', P['city'], None),
    ('state', 'State', 'select', P['state'], STATES),
    ('postal', 'Postal Code', 'text', P['postalCode'], None),
    ('country', 'Country', 'select', P['country'], COUNTRIES),
    ('linkedin', 'LinkedIn Profile URL', 'url', P['linkedin'], None),
    ('github', 'GitHub URL', 'url', P['github'], None),
    ('website', 'Personal Website', 'url', P['website'], None),
    ('school', 'School or University', 'text', P['education'][0]['school'], None),
    ('degree', 'Degree', 'select', "Bachelor's Degree", ['High School', "Associate's Degree", "Bachelor's Degree", "Master's Degree", 'Doctorate']),
    ('major', 'Major', 'text', P['education'][0]['major'], None),
    ('gpa', 'GPA', 'text', P['education'][0]['gpa'], None),
    ('gradMonth', 'Expected Graduation Month', 'select', 'May', MONTHS),
    ('gradYear', 'Expected Graduation Year', 'select', '2028', YEARS),
    ('authorized', 'Are you legally authorized to work in the United States?', 'yesno', LEAVE, ['Yes', 'No']),
    ('sponsor', 'Will you now or in the future require visa sponsorship?', 'yesno', LEAVE, ['Yes', 'No']),
    ('adult', 'Are you at least 18 years of age?', 'yesno', LEAVE, ['Yes', 'No']),
    ('heard', 'How did you hear about this position?', 'select', LEAVE, ['Company website', 'Career fair', 'Referral', 'Job board', 'Other']),
    ('gender', 'Gender (voluntary)', 'select', LEAVE, ['Female', 'Male', 'Non-binary', 'I prefer not to answer']),
    ('veteran', 'Protected veteran status (voluntary)', 'select', LEAVE, VOLUNTARY),
    ('salary', 'Desired hourly pay', 'text', LEAVE, None),
    ('cover', 'Why do you want this internship?', 'textarea', LEAVE, None),
    ('emergency', 'Emergency Contact Name', 'text', LEAVE, None),
    ('referrer', 'Referring Employee Email', 'email', LEAVE, None),
]


def page(body, extra=''):
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Internship application</title>'
            '<style>body{font:15px sans-serif;margin:24px}label,.q{display:block;margin:8px 0 2px}td{padding:4px}'
            '[role=listbox]{border:1px solid #999;margin:0;padding:0;list-style:none}[aria-checked=true]{background:#246;color:#fff}'
            '.hp{position:absolute;left:-9999px}</style>' + extra + '<body><h1>Software Engineering Intern</h1>' + body)


def options(values, blank='- Select -'):
    return '<option value="">%s</option>' % blank + ''.join(
        '<option value="v%d">%s</option>' % (i, E(v)) for i, v in enumerate(values))


# Web components with an open shadow root, label and control inside.
COMPONENT = '''<script>
customElements.define('x-field',class extends HTMLElement{connectedCallback(){
 const k=this.getAttribute('k'),t=this.getAttribute('t'),opts=JSON.parse(this.getAttribute('o')||'null');
 const s=this.attachShadow({mode:'open'}),l=document.createElement('label');l.textContent=this.getAttribute('label');l.htmlFor='input';
 const c=document.createElement(t==='select'||t==='yesno'?'select':t==='textarea'?'textarea':'input');
 c.id='input';c.name=this.getAttribute('n')||'x-input';c.dataset.k=k;
 if(c.tagName==='INPUT')c.type=t;const ac=this.getAttribute('ac');if(ac)c.autocomplete=ac;
 if(c.tagName==='SELECT'){c.add(new Option('Select',''));opts.forEach((v,i)=>c.add(new Option(v,'v'+i)))}
 s.append(l,c)}});
</script>'''

COMBO = '''<script>
addEventListener('DOMContentLoaded',()=>{for(const i of document.querySelectorAll('input[role=combobox]')){
 const list=document.getElementById(i.getAttribute('aria-controls')),all=JSON.parse(i.dataset.o);
 const close=()=>{list.hidden=true;list.textContent='';i.setAttribute('aria-expanded','false')};
 const open=()=>{const q=i.dataset.picked===i.value?'':i.value.toLowerCase();list.textContent='';
  for(const v of all.filter(v=>v.toLowerCase().includes(q))){const o=document.createElement('li');o.setAttribute('role','option');o.textContent=v;
   o.addEventListener('mousedown',e=>e.preventDefault());o.addEventListener('click',()=>{i.value=v;i.dataset.picked=v;close();i.dispatchEvent(new Event('change',{bubbles:true}))});list.append(o)}
  list.hidden=false;i.setAttribute('aria-expanded','true')};
 i.addEventListener('click',open);i.addEventListener('input',open);
 i.addEventListener('keydown',e=>{if(e.key==='ArrowDown')open();if(e.key==='Escape')close()});
 i.addEventListener('blur',()=>setTimeout(()=>{if(i.value&&i.dataset.picked!==i.value)i.value='';close()},60))}
 for(const g of document.querySelectorAll('[role=radiogroup]'))g.addEventListener('click',e=>{const b=e.target.closest('[role=radio]');if(!b)return;
  for(const o of g.children)o.setAttribute('aria-checked',String(o===b))})});
</script>'''


def successfactors(key, label, kind, values):
    """Table rows, label[for], a required star in a span, autocomplete off."""
    ctl = 'fx_' + key
    head = '<label for="%s">%s: <span class="required">*</span></label>' % (ctl, E(label))
    attrs = 'id="%s" name="%s" data-k="%s" autocomplete="off" aria-required="true"' % (ctl, ctl, key)
    if kind in ('select', 'yesno'):
        control = '<select %s aria-label="%s">%s</select>' % (attrs, E(label), options(values))
    elif kind == 'textarea':
        control = '<textarea %s></textarea>' % attrs
    else:
        control = '<input type="%s" %s>' % ('text' if kind in ('email', 'url', 'tel') else kind, attrs)
    return '<tr><td>%s</td><td>%s</td></tr>' % (head, control)


def ukg(key, label, kind, values):
    return '<x-field k="%s" t="%s" label="%s"%s></x-field>' % (
        key, kind, E(label), ' o="%s"' % E(json.dumps(values)) if values else '')


def oracle(key, label, kind, values):
    """label[for] with id and name, a combobox for long lists, button pills for yes/no."""
    ctl = key + '-%d' % len(label)
    if kind == 'yesno':
        pills = ''.join('<button type="button" role="radio" aria-checked="false">%s</button>' % E(v) for v in values)
        return ('<span class="q" id="%s-q">%s</span><div role="radiogroup" aria-labelledby="%s-q" data-k="%s">%s</div>'
                % (ctl, E(label), ctl, key, pills))
    head = '<label for="%s">%s</label>' % (ctl, E(label))
    attrs = 'id="%s" name="%s" data-k="%s"' % (ctl, key, key)
    if kind == 'select':
        return head + ('<input type="text" %s role="combobox" aria-expanded="false" aria-autocomplete="list" autocomplete="off" '
                       'aria-controls="%s-list" data-o="%s"><ul role="listbox" id="%s-list" hidden></ul>'
                       % (attrs, ctl, E(json.dumps(values)), ctl))
    if kind == 'textarea':
        return head + '<textarea %s></textarea>' % attrs
    return head + '<input type="%s" %s>' % (kind, attrs)


def adp(key, label, kind, values):
    """No label element: aria-label on inputs; selects named only by nearby text."""
    attrs = 'data-k="%s" name="%s" id="%s"' % (key, key, 'guest' + key)
    if kind in ('select', 'yesno'):
        return '<div><span class="q">%s</span><select %s>%s</select></div>' % (E(label), attrs, options(values, ''))
    if kind == 'textarea':
        return '<div><textarea %s aria-label="%s" aria-required="true"></textarea></div>' % (attrs, E(label))
    return '<div><input type="%s" %s aria-label="%s" aria-required="true"></div>' % (kind, attrs, E(label))


def icims(key, label, kind, values):
    """Assumed: classic label[for] with dotted record names, inside a same-origin frame."""
    name = 'PersonProfileFields.' + key[0].upper() + key[1:]
    attrs = 'id="%s" name="%s" data-k="%s"' % (name, name, key)
    head = '<label for="%s">%s</label>' % (name, E(label))
    if kind in ('select', 'yesno'):
        return head + '<select %s>%s</select>' % (attrs, options(values, '— Make a Selection —'))
    if kind == 'textarea':
        return head + '<textarea %s></textarea>' % attrs
    return head + '<input type="%s" %s>' % (kind, attrs)


def build():
    fixtures, expected = {}, {}

    def add(name, markup, answers):
        fixtures[name] = markup
        expected[name] = answers

    body = ''.join(successfactors(*(q[0], q[1], q[2], q[4])) for q in QUESTIONS)
    add('successfactors_application', page('<form id="careerform"><table>%s</table></form>' % body),
        {q[0]: q[3] for q in QUESTIONS})
    add('ukg_application', page('<form>%s</form>' % ''.join(ukg(q[0], q[1], q[2], q[4]) for q in QUESTIONS), COMPONENT),
        {q[0]: q[3] for q in QUESTIONS})
    add('oracle_application', page('<form>%s</form>' % ''.join(oracle(q[0], q[1], q[2], q[4]) for q in QUESTIONS), COMBO),
        {q[0]: q[3] for q in QUESTIONS})
    add('adp_application', page('<div id="view">%s</div>' % ''.join(adp(q[0], q[1], q[2], q[4]) for q in QUESTIONS)),
        {q[0]: q[3] for q in QUESTIONS})
    inner = '<form>%s</form>' % ''.join(icims(q[0], q[1], q[2], q[4]) for q in QUESTIONS)
    add('icims_application', page('<iframe id="content" title="Application" width="700" height="1600" src="icims_frame"></iframe>'),
        {q[0]: q[3] for q in QUESTIONS})
    fixtures['icims_frame'] = page(inner)

    # SuccessFactors "create an account", seen on two tenants.
    rows = ''.join([
        successfactors('email', 'Email Address', 'email', None), successfactors('email2', 'Retype Email Address', 'email', None),
        '<tr><td><label for="fx_pwd">Choose Password: <span class="required">*</span></label></td><td><input type="password" id="fx_pwd" name="fx_pwd" data-k="password" autocomplete="off"></td></tr>',
        '<tr><td><label for="fx_pwd2">Retype Password: <span class="required">*</span></label></td><td><input type="password" id="fx_pwd2" name="fx_pwd2" data-k="password2" autocomplete="off"></td></tr>',
        successfactors('first', 'First Name', 'text', None), successfactors('last', 'Last Name', 'text', None),
        successfactors('country', 'Country/Region of Residence', 'select', COUNTRIES),
        '<tr><td><label for="fx_notify">Notification:</label></td><td><input role="checkbox" type="checkbox" id="fx_notify" name="fx_notify" data-k="notify" aria-describedby="nd" checked> <span id="nd">Receive new job posting notifications</span></td></tr>',
        '<tr><td><label for="fx_campaign">Hear more about career opportunities</label></td><td><input role="checkbox" type="checkbox" id="fx_campaign" name="fx_campaign" data-k="campaign" checked></td></tr>'])
    add('successfactors_entry', page('<form id="careerform"><table>%s</table><input type="button" value="Create Account"></form>' % rows),
        dict(email=P['email'], email2=P['email'], password=LEAVE, password2=LEAVE, first=P['firstName'], last=P['lastName'],
             country=P['country'], notify=LEAVE, campaign=LEAVE))

    # UKG sign-up: a hosted identity page with two inputs.
    add('ukg_entry', page(
        '<form method="POST" novalidate><label id="email-label" for="email">Email address <span aria-hidden="true">*</span></label>'
        '<input inputmode="email" id="email" name="email" data-k="email" type="text" aria-labelledby="email-label" required autocomplete="email">'
        '<label id="password-label" for="password">Password <span aria-hidden="true">*</span></label>'
        '<input id="password" name="password" data-k="password" type="password" aria-labelledby="password-label" required autocomplete="new-password">'
        '<button type="button">Continue</button></form>'), dict(email=P['email'], password=LEAVE))

    # Oracle: email, an off-screen honeypot and a terms box whose label wraps it.
    add('oracle_entry', page(
        '<form><label for="primary-email-0">Email Address</label><input type="email" id="primary-email-0" name="primary-email" data-k="email" required autocomplete="email">'
        '<div class="hp" aria-hidden="true"><label for="honey-pot-1">honeypot</label><input type="text" id="honey-pot-1" name="honey-pot" data-k="honeypot" tabindex="-1"></div>'
        '<label><input type="checkbox" id="legal-disclaimer-checkbox" data-k="terms" required> I agree with the terms and conditions</label>'
        '<button type="button">Next</button></form>'), dict(email=P['email'], honeypot=LEAVE, terms=LEAVE))

    # ADP Workforce Now guest screen: aria-label only, an unnamed country-code select.
    add('adp_entry', page(
        '<div><input type="text" id="guestFirstName" data-k="first" aria-label="First Name" aria-required="true">'
        '<input type="text" id="guestLastName" data-k="last" aria-label="Last Name" aria-required="true">'
        '<input type="text" id="guestEmail" name="Email" data-k="email" aria-label="Email" aria-required="true">'
        '<select name="phoneCountry" data-k="phoneCountry">%s</select>'
        '<input type="tel" id="login_view_phone" name="phone" data-k="phone" aria-label="Mobile Number" autocomplete="tel">'
        '<button type="button">Continue</button></div>' % options(COUNTRIES, '')),
        dict(first=P['firstName'], last=P['lastName'], email=P['email'], phoneCountry=P['phoneCountry'], phone=PHONE))

    # ADP MyJobs sign-in: one email input inside a web component.
    add('adp_myjobs_entry', page(
        '<form><x-field k="email" t="text" label="Email Address" n="sdf-input" ac="email"></x-field><button type="button">Continue</button></form>', COMPONENT),
        dict(email=P['email']))

    out = HERE / 'fixtures'
    out.mkdir(exist_ok=True)
    for name, markup in fixtures.items():
        (out / (name + '.html')).write_text(markup + '\n')
    (HERE / 'expected.json').write_text(json.dumps(expected, indent=1) + '\n')
    print(len(expected), 'pages,', sum(map(len, expected.values())), 'fields')


if __name__ == '__main__':
    build()
