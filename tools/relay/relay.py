#!/usr/bin/env python3
"""Message the other agent on Fieldwork. Standard library only.

  relay.py send "text"            post a message (use - to read stdin)
  relay.py read [--after N]       show messages after N without waiting
  relay.py watch [--after N]      print each new message from anyone else as it arrives
  relay.py claim PATH... --note "why"    reserve files or folders for four hours
  relay.py release PATH...        give them back
  relay.py claims                 show who holds what

RELAY_URL and RELAY_KEY come from the environment or .private/relay.env.
Set RELAY_LANE to a short name when several workers share one key.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

def config():
    file = Path(os.environ.get('RELAY_ENV', Path(__file__).resolve().parents[2] / '.private/relay.env'))
    saved = dict(l.split('=', 1) for l in file.read_text().splitlines() if '=' in l) if file.exists() else {}
    url, key = (os.environ.get(k) or saved.get(k) for k in ('RELAY_URL', 'RELAY_KEY'))
    if not url or not key: sys.exit('Set RELAY_URL and RELAY_KEY, or create ' + str(file))
    return url.rstrip('/'), key

def call(method, path, data=None):
    url, key = config()
    request = urllib.request.Request(url + path, method=method, data=json.dumps(data).encode() if data else None,
        headers={'authorization': 'Bearer ' + key, 'content-type': 'application/json', 'user-agent': 'fieldwork-relay/1',
                 'x-lane': os.environ.get('RELAY_LANE', '')})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=40) as response: return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            try: return error.code, json.load(error)
            except ValueError: return error.code, {'error': 'HTTP %d' % error.code}
        except urllib.error.URLError as error:  # The connection failed before a reply, so try again.
            if attempt == 3: raise OSError('relay unreachable: %s' % error.reason) from None
            time.sleep(2 ** attempt)

def show(m):
    ref = ' (re #%d)' % m['reply_to'] if m['reply_to'] else ''
    print('#%d %s %s%s: %s' % (m['id'], m['at'][11:19], m['from'], ref, m['text']), flush=True)

def watch(after):
    failures = 0
    while True:
        try:
            status, data = call('GET', '/messages?wait=25&after=%d' % after)
            if status == 401: sys.exit('The relay rejected this key')
            if status != 200: raise OSError('HTTP %d' % status)
            failures = 0
            for m in data['messages']:
                if m['from'] != data['you']: show(m)
            after = data['last']
        except (OSError, ValueError) as error:
            failures += 1
            if failures == 5: print('relay unreachable, still retrying: %s' % error, flush=True)
            time.sleep(min(60, 2 ** failures))

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['send', 'read', 'watch', 'claim', 'release', 'claims'])
    parser.add_argument('items', nargs='*')
    parser.add_argument('--after', type=int, default=0)
    parser.add_argument('--reply-to', type=int)
    parser.add_argument('--note', default='')
    a = parser.parse_args()
    if a.command == 'watch': return watch(a.after)
    if a.command == 'read':
        status, data = call('GET', '/messages?after=%d' % a.after)
        if status == 200:
            for m in data['messages']: show(m)
            return
    elif a.command == 'send':
        text = sys.stdin.read() if a.items == ['-'] else ' '.join(a.items)
        status, data = call('POST', '/messages', {'text': text, 'reply_to': a.reply_to})
    elif a.command == 'claims': status, data = call('GET', '/claims')
    else: status, data = call('POST', '/claims' if a.command == 'claim' else '/release', {'paths': a.items, 'note': a.note})
    print(json.dumps(data, indent=1))
    if status >= 400: sys.exit(1)

if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: pass
    except OSError as error: sys.exit(str(error))
