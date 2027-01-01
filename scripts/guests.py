#!/usr/bin/env python3
"""Plugs in a module for everybody who opened a "Take a slot" issue.

guests.py collect  adds the authors of all open requests to data/guests.json
guests.py reply    thanks them and closes the requests that were collected

Every run looks at all open requests, so nobody is lost when several arrive at once.
Only the login that GitHub itself reports is used, never the text of the issue.
"""
import json
import os
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUESTS = ROOT / 'data' / 'guests.json'
PENDING = pathlib.Path(os.environ.get('RUNNER_TEMP', '.')) / 'pending-guests.json'
API = f'https://api.github.com/repos/{os.environ.get("GITHUB_REPOSITORY", "19Admin96/19Admin96")}'
TITLE = 'take a slot'


def call(path, data=None, method=None):
    request = urllib.request.Request(
        API + path, method=method, data=None if data is None else json.dumps(data).encode(),
        headers={'Authorization': f'bearer {os.environ["GITHUB_TOKEN"]}', 'Content-Type': 'application/json',
                 'Accept': 'application/vnd.github+json', 'User-Agent': 'profile-pictures'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def requests_in(issues):
    """The issues that ask for a slot, oldest first."""
    return [{'number': issue['number'], 'login': issue['user']['login'], 'date': issue['created_at'][:10]}
            for issue in sorted(issues, key=lambda issue: issue['number'])
            if 'pull_request' not in issue and issue['title'].strip().lower().startswith(TITLE)
            and re.fullmatch(r'[A-Za-z0-9-]{1,39}', issue['user']['login'])]


def add(guests, wanted):
    """The guest list with the new names at the end, each name once."""
    known = {guest['login'].lower() for guest in guests}
    result = list(guests)
    for one in wanted:
        if one['login'].lower() not in known:
            known.add(one['login'].lower())
            result.append({'login': one['login'], 'date': one['date']})
    return result


def collect():
    wanted = requests_in(call('/issues?state=open&per_page=100&sort=created&direction=asc'))
    guests = add(json.loads(GUESTS.read_text()), wanted)
    GUESTS.write_text('[\n' + ',\n'.join('  ' + json.dumps(guest) for guest in guests) + '\n]\n')
    PENDING.write_text(json.dumps(wanted))
    print(f'{len(wanted)} requests, {len(guests)} modules')


def reply():
    for one in json.loads(PENDING.read_text()):
        call(f'/issues/{one["number"]}/comments', {
            'body': 'Your module is plugged in. It lights up on [the profile](https://github.com/19Admin96) within a few minutes. Thank you for stopping by.'})
        call(f'/issues/{one["number"]}', {'state': 'closed', 'state_reason': 'completed'}, 'PATCH')


if __name__ == '__main__':
    {'collect': collect, 'reply': reply}[sys.argv[1]]()
