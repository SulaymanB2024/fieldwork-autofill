#!/usr/bin/env python3
"""Print each invented résumé to PDF, parse it in headless Chromium with the vendored PDF.js, and score it.

    python prototypes/resume/run.py                 # scores for both sets
    python prototypes/resume/run.py --diff dev      # also list every dev-set miss and error
"""
import argparse
import asyncio
import base64
import json
import subprocess
import sys
import unicodedata
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILES = {'/parser.js': HERE / 'parser.js', '/pdf.mjs': ROOT / 'extension/vendor/pdf.min.mjs',
         '/pdf.worker.mjs': ROOT / 'extension/vendor/pdf.worker.min.mjs'}
ORIGIN = 'http://localhost'
FIELDS = {'education': 'school degree major startDate endDate gpa gpaScale'.split(),
          'experience': 'company jobTitle location startDate endDate current'.split()}
WRONG_COST = 5
PARSE = '''async b64 => {
  const pdf = await import('/pdf.mjs'); pdf.GlobalWorkerOptions.workerSrc = '/pdf.worker.mjs';
  const data = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const task = pdf.getDocument({data, isEvalSupported: false, disableFontFace: true, useSystemFonts: false});
  try { const doc = await task.promise; return FWResumeSections.parse(await FWResumeSections.read(doc)); }
  finally { await task.destroy(); }
}'''


def norm(field, value):
    if value in ('', None, False):
        return ''
    if value is True:
        return 'true'
    text = unicodedata.normalize('NFKC', str(value)).replace('’', "'").replace('–', '-').replace('—', '-')
    text = ' '.join(text.split()).strip(' ,;:|').casefold()
    if field in ('gpa', 'gpaScale'):
        try:
            return str(float(text))
        except ValueError:
            return text
    return text


def align(kind, expected, got):
    """Pair records greedily by agreeing fields; a pair needs a shared name or two shared values."""
    pairs = []
    for i, e in enumerate(expected):
        for j, g in enumerate(got):
            same = [f for f in FIELDS[kind] if norm(f, e.get(f)) and norm(f, e.get(f)) == norm(f, g.get(f))]
            named = {'school', 'company', 'jobTitle', 'degree'} & set(same)
            if named or len(same) >= 2:
                pairs.append((len(same) + len(named), i, j))
    used_e, used_g, result = set(), set(), []
    for _, i, j in sorted(pairs, key=lambda p: (-p[0], p[1], p[2])):
        if i not in used_e and j not in used_g:
            used_e.add(i)
            used_g.add(j)
            result.append((expected[i], got[j]))
    result += [(e, {}) for i, e in enumerate(expected) if i not in used_e]
    result += [({}, g) for j, g in enumerate(got) if j not in used_g]
    return result


def score(expected, parsed, threshold):
    tally = {'expected': 0, 'correct': 0, 'blank': 0, 'wrong': 0}
    notes = []
    for kind, fields in FIELDS.items():
        got = [{k: v['value'] for k, v in r.items() if v['confidence'] >= threshold} for r in parsed[kind]]
        got = [r for r in got if r]
        for want, have in align(kind, expected[kind], got):
            for field in fields:
                w, h = norm(field, want.get(field)), norm(field, have.get(field))
                tally['expected'] += bool(w)
                if w and w == h:
                    tally['correct'] += 1
                elif h:
                    tally['wrong'] += 1
                    notes.append(f'WRONG {kind}.{field}: got {have[field]!r} want {want.get(field, "")!r}')
                elif w:
                    tally['blank'] += 1
                    notes.append(f'blank {kind}.{field}: want {want[field]!r}')
    return tally, notes


def summary(label, results):
    total = {k: sum(t[k] for t in results) for k in ('expected', 'correct', 'blank', 'wrong')}
    points = total['correct'] - WRONG_COST * total['wrong']
    clean = sum(t['wrong'] == 0 for t in results)
    filled = total['correct'] + total['wrong']
    print(f"  {label:<22} score {points / total['expected']:6.3f}   correct {total['correct']}/{total['expected']}"
          f"   blank {total['blank']}   wrong {total['wrong']}"
          f"   precision {total['correct'] / filled if filled else 1:.3f}   résumés with no wrong value {clean}/{len(results)}")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diff', choices=['dev', 'heldout', 'fresh'], help='list misses for one set (heldout ends its blindness)')
    parser.add_argument('--keep-pdf', type=Path, help='also write the generated PDFs to this folder')
    args = parser.parse_args()
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        printer = await browser.new_page()
        await printer.route('**/*', lambda route: route.abort())
        reader = await browser.new_page()

        async def serve(route):
            path = route.request.url[len(ORIGIN):]
            if path in FILES:
                await route.fulfill(path=FILES[path], content_type='text/javascript; charset=utf-8')
            elif path == '/':
                await route.fulfill(body='<!doctype html><meta charset="utf-8"><script src="/parser.js" charset="utf-8"></script>', content_type='text/html')
            else:
                await route.abort()

        await reader.route('**/*', serve)
        errors = []
        reader.on('pageerror', lambda e: errors.append(str(e)))
        await reader.goto(ORIGIN + '/')
        print(f'Score = (correct − {WRONG_COST} × wrong) / stated fields. 1 is perfect, 0 is importing nothing.')
        threshold = await reader.evaluate('FWResumeSections.PREFILL')
        for name in ('dev', 'heldout', 'fresh'):
            cases = sorted((HERE / 'cases' / name).glob('*.html'))
            if not cases:
                sys.exit(f'No cases in cases/{name}')
            prefill, everything, details = [], [], []
            for path in cases:
                await printer.set_content(path.read_text(encoding='utf-8'), wait_until='load')
                pdf = await printer.pdf(format='Letter', prefer_css_page_size=True)
                if args.keep_pdf:
                    args.keep_pdf.mkdir(parents=True, exist_ok=True)
                    (args.keep_pdf / f'{name}-{path.stem}.pdf').write_bytes(pdf)
                parsed = await reader.evaluate(PARSE, base64.b64encode(pdf).decode())
                expected = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
                tally, notes = score(expected, parsed, threshold)
                prefill.append(tally)
                everything.append(score(expected, parsed, 0)[0])
                details.append((path.stem, notes))
            print(f'\n{name}: {len(cases)} résumés')
            summary(f'prefill (≥{threshold})', prefill)
            summary('all suggestions', everything)
            if args.diff == name:
                for stem, notes in details:
                    if notes:
                        print(f'\n  {stem}\n    ' + '\n    '.join(notes))
        await browser.close()
        if errors:
            sys.exit('Page errors: ' + '; '.join(errors))
    # The imported rows must keep the extension's record shape.
    print(flush=True)
    if subprocess.run(['node', str(HERE / 'check_record.cjs')]).returncode:
        sys.exit('Record shape check failed')


if __name__ == '__main__':
    asyncio.run(main())
