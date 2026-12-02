#!/usr/bin/env python3
"""Pulls live GitHub stats (repos, commits, LOC, languages,
pinned/top projects, recent public events) and regenerates dark.svg & light.svg."""

import datetime
import hashlib
import json as json_lib
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

try:
    import requests
except ImportError:
    requests = None

from render_svg import PROFILE_CONFIG, demo_stats, write_svgs

HEADERS = {}
USER_NAME = ''
OWNER_ID = None

QUERY_COUNT = {
    'user_getter': 0,
    'follower_getter': 0,
    'graph_repos_stars': 0,
    'recursive_loc': 0,
    'loc_query': 0,
    'languages_getter': 0,
    'projects_getter': 0,
    'recent_events': 0,
}


def init_env():
    """Initialize auth headers and username from environment variables."""
    global HEADERS, USER_NAME
    token = os.environ.get('ACCESS_TOKEN')
    user = os.environ.get('USER_NAME')
    if not token or not user:
        missing = [k for k, v in (('ACCESS_TOKEN', token), ('USER_NAME', user)) if not v]
        raise RuntimeError(f"Missing required environment variable(s): {', '.join(missing)}")
    os.makedirs('cache', exist_ok=True)
    HEADERS = {
        'authorization': 'token ' + token,
        'accept': 'application/vnd.github+json',
    }
    USER_NAME = user


# ── Helpers ──────────────────────────────────────────────────────────────────

class _UrllibResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.text = body

    def json(self):
        return json_lib.loads(self.text)


def _http_request(method, url, json=None, headers=None, timeout=30):
    if requests is not None:
        if method == 'POST':
            return requests.post(url, json=json, headers=headers, timeout=timeout)
        return requests.get(url, headers=headers, timeout=timeout)

    req_headers = dict(headers or {})
    data = None
    if json is not None:
        data = json_lib.dumps(json).encode('utf-8')
        req_headers.setdefault('Content-Type', 'application/json')
    req_headers.setdefault('User-Agent', 'zaevotic-profile-updater')
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return _UrllibResponse(resp.status, resp.read().decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as err:
        return _UrllibResponse(err.code, err.read().decode('utf-8', errors='replace'))


def simple_request(func_name, query, variables):
    """POST to GitHub GraphQL; raise on non-200 or GraphQL errors."""
    request = _http_request(
        'POST',
        'https://api.github.com/graphql',
        json={'query': query, 'variables': variables},
        headers=HEADERS,
        timeout=30,
    )
    if request.status_code == 200:
        payload = request.json()
        if 'errors' in payload and not payload.get('data'):
            raise Exception(func_name, 'graphql errors', payload['errors'])
        return request
    raise Exception(func_name, 'failed with', request.status_code, request.text, QUERY_COUNT)


def query_count(funct_id):
    QUERY_COUNT[funct_id] += 1


def perf_counter(funct, *args):
    start = time.perf_counter()
    result = funct(*args)
    return result, time.perf_counter() - start


def formatter(label, diff):
    print('{:<23}'.format('   ' + label + ':'), end='')
    if diff > 1:
        print('{:>12}'.format('%.4f' % diff + ' s '))
    else:
        print('{:>12}'.format('%.4f' % (diff * 1000) + ' ms'))


def relative_time(iso_ts):
    """Convert ISO8601 UTC timestamp to compact relative string (e.g. 2h ago, 3d ago)."""
    dt = datetime.datetime.fromisoformat(iso_ts.replace('Z', '+00:00'))
    delta = datetime.datetime.now(datetime.timezone.utc) - dt
    secs = max(0, int(delta.total_seconds()))
    if secs < 3600:
        return f'{max(1, secs // 60)}m ago'
    if secs < 86400:
        return f'{secs // 3600}h ago'
    days = secs // 86400
    if days < 30:
        return f'{days}d ago'
    if days < 365:
        return f'{days // 30}mo ago'
    return f'{days // 365}y ago'


# ── GitHub data fetchers ──────────────────────────────────────────────────────

def user_getter(username):
    query_count('user_getter')
    query = '''
    query($login: String!) {
        user(login: $login) { id createdAt }
    }'''
    req = simple_request(user_getter.__name__, query, {'login': username})
    data = req.json()['data']['user']
    return {'id': data['id']}, data['createdAt']


def follower_getter(username):
    query_count('follower_getter')
    query = '''
    query($login: String!) {
        user(login: $login) { followers { totalCount } }
    }'''
    req = simple_request(follower_getter.__name__, query, {'login': username})
    return int(req.json()['data']['user']['followers']['totalCount'])


def graph_repos_stars(count_type, owner_affiliation, cursor=None):
    query_count('graph_repos_stars')
    query = '''
    query($owner_affiliation: [RepositoryAffiliation], $login: String!, $cursor: String) {
        user(login: $login) {
            repositories(first: 100, after: $cursor, ownerAffiliations: $owner_affiliation) {
                totalCount
                edges {
                    node {
                        ... on Repository {
                            nameWithOwner
                            stargazers { totalCount }
                        }
                    }
                }
                pageInfo { endCursor hasNextPage }
            }
        }
    }'''
    variables = {'owner_affiliation': owner_affiliation, 'login': USER_NAME, 'cursor': cursor}
    req = simple_request(graph_repos_stars.__name__, query, variables)
    repos = req.json()['data']['user']['repositories']
    if count_type == 'repos':
        return repos['totalCount']
    elif count_type == 'stars':
        total = sum(
            e['node']['stargazers']['totalCount']
            for e in (repos.get('edges') or [])
            if e and e.get('node')
        )
        if repos['pageInfo']['hasNextPage']:
            total += graph_repos_stars('stars', owner_affiliation, repos['pageInfo']['endCursor'])
        return total


def languages_getter(username, cursor=None, totals=None):
    """Aggregate language byte counts across owned non-fork repositories."""
    if totals is None:
        totals = defaultdict(int)
    query_count('languages_getter')
    query = '''
    query($login: String!, $cursor: String) {
        user(login: $login) {
            repositories(first: 100, after: $cursor, ownerAffiliations: [OWNER], isFork: false) {
                nodes {
                    languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
                        edges {
                            size
                            node { name }
                        }
                    }
                }
                pageInfo { endCursor hasNextPage }
            }
        }
    }'''
    req = simple_request(languages_getter.__name__, query, {'login': username, 'cursor': cursor})
    repos = req.json()['data']['user']['repositories']
    for node in (repos.get('nodes') or []):
        if not node or not node.get('languages'):
            continue
        for edge in (node['languages'].get('edges') or []):
            if edge and edge.get('node'):
                totals[edge['node']['name']] += int(edge['size'])
    if repos['pageInfo']['hasNextPage']:
        return languages_getter(username, repos['pageInfo']['endCursor'], totals)

    grand = sum(totals.values())
    if grand == 0:
        return []

    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:5]
    other_bytes = sum(sz for _, sz in ranked[5:])
    result = [{'name': name, 'pct': round(sz * 100.0 / grand, 1)} for name, sz in top]
    if other_bytes > 0:
        other_pct = round(other_bytes * 100.0 / grand, 1)
        if other_pct >= 1.0:
            result.append({'name': 'Other', 'pct': other_pct})
    return result


def projects_getter(username, featured=None):
    """Fetch up to 4 projects for `- Projects`.

    If `featured` (from PROFILE_CONFIG['featured_projects']) is non-empty, fetches
    live metadata (description, stars, primaryLanguage) for those exact repos in
    the configured order in a single aliased GraphQL query.
    Otherwise, pulls pinned repos and backfills with recently-pushed public repos.
    """
    query_count('projects_getter')

    if featured:
        specs = []
        for entry in featured[:4]:
            if isinstance(entry, str):
                specs.append({'ref': entry, 'description': None})
            elif isinstance(entry, dict) and entry.get('name'):
                specs.append({'ref': entry['name'], 'description': entry.get('description')})

        if specs:
            fields = []
            variables = {}
            for i, spec in enumerate(specs):
                ref = spec['ref']
                owner, name = ref.split('/', 1) if '/' in ref else (username, ref)
                variables[f'o{i}'] = owner
                variables[f'n{i}'] = name
                fields.append(
                    f'r{i}: repository(owner: $o{i}, name: $n{i}) {{\n'
                    f'    name\n'
                    f'    description\n'
                    f'    stargazerCount\n'
                    f'    primaryLanguage {{ name }}\n'
                    f'}}'
                )
            var_defs = ', '.join(
                f'$o{i}: String!, $n{i}: String!' for i in range(len(specs))
            )
            query = f'query({var_defs}) {{\n' + '\n'.join(fields) + '\n}'
            req = simple_request(projects_getter.__name__, query, variables)
            data = req.json().get('data') or {}
            projects = []
            for i, spec in enumerate(specs):
                node = data.get(f'r{i}')
                if not node:
                    continue
                projects.append({
                    'name': node['name'],
                    'description': spec['description'] or node.get('description') or 'no description',
                    'stars': int(node.get('stargazerCount', 0)),
                    'language': (node.get('primaryLanguage') or {}).get('name', ''),
                })
            return projects

    query = '''
    query($login: String!) {
        user(login: $login) {
            pinnedItems(first: 4, types: REPOSITORY) {
                nodes {
                    ... on Repository {
                        name
                        description
                        stargazerCount
                        primaryLanguage { name }
                    }
                }
            }
            repositories(
                first: 10,
                ownerAffiliations: [OWNER],
                isFork: false,
                privacy: PUBLIC,
                orderBy: {field: PUSHED_AT, direction: DESC}
            ) {
                nodes {
                    name
                    description
                    stargazerCount
                    primaryLanguage { name }
                }
            }
        }
    }'''
    req = simple_request(projects_getter.__name__, query, {'login': username})
    user = req.json()['data']['user'] or {}
    seen = set()
    projects = []

    def add_node(node):
        if not node or not node.get('name'):
            return
        name = node['name']
        if name in seen or name.lower() == username.lower():
            return
        seen.add(name)
        projects.append({
            'name': name,
            'description': node.get('description') or 'no description',
            'stars': int(node.get('stargazerCount', 0)),
            'language': (node.get('primaryLanguage') or {}).get('name', ''),
        })

    for n in ((user.get('pinnedItems') or {}).get('nodes') or []):
        add_node(n)
    for n in ((user.get('repositories') or {}).get('nodes') or []):
        if len(projects) >= 4:
            break
        add_node(n)
    return projects[:4]


def recent_events_getter(username):
    """Fetch up to 4 recent public GitHub events via REST API."""
    query_count('recent_events')
    resp = _http_request(
        'GET',
        f'https://api.github.com/users/{username}/events/public?per_page=30',
        headers=HEADERS,
        timeout=30,
    )
    if resp.status_code != 200:
        return []

    events = sorted(resp.json(), key=lambda e: e.get('created_at', ''), reverse=True)
    items = []
    for ev in events:
        etype = ev.get('type', '')
        repo_full = (ev.get('repo') or {}).get('name', '')
        repo = repo_full.split('/')[-1] if '/' in repo_full else repo_full
        payload = ev.get('payload') or {}
        when = relative_time(ev.get('created_at', datetime.datetime.now(datetime.timezone.utc).isoformat()))

        action = None
        if etype == 'PushEvent':
            commits = payload.get('commits') or []
            n = payload.get('size') or len(commits) or 0
            if n > 0:
                word = 'commit' if n == 1 else 'commits'
                action = f'pushed {n} {word}'
            else:
                action = 'pushed commits'
        elif etype == 'CreateEvent':
            ref_type = payload.get('ref_type', 'repo')
            if ref_type == 'repository':
                action = 'created repo'
            elif ref_type == 'branch':
                action = f"created branch {payload.get('ref', '')}".strip()
            elif ref_type == 'tag':
                action = f"tagged {payload.get('ref', '')}".strip()
        elif etype == 'PullRequestEvent':
            pr_act = payload.get('action', 'updated')
            if pr_act in ('opened', 'closed', 'reopened'):
                if pr_act == 'closed' and (payload.get('pull_request') or {}).get('merged'):
                    pr_act = 'merged'
                action = f'{pr_act} PR'
        elif etype == 'IssuesEvent':
            iss_act = payload.get('action', 'updated')
            if iss_act in ('opened', 'closed'):
                action = f'{iss_act} issue'
        elif etype == 'ReleaseEvent':
            action = 'published release'
        elif etype == 'WatchEvent':
            action = 'starred repo'

        if action and repo:
            key = (action, repo)
            if not items or (items[-1]['action'], items[-1]['target']) != key:
                items.append({'when': when, 'action': action, 'target': repo})
        if len(items) >= 4:
            break
    return items


# ── Lines-of-code cache system ───────────────────────────────────────────────

def loc_query(owner_affiliation, comment_size=0, force_cache=False, cursor=None, edges=None):
    if edges is None:
        edges = []
    query_count('loc_query')
    query = '''
    query($owner_affiliation: [RepositoryAffiliation], $login: String!, $cursor: String) {
        user(login: $login) {
            repositories(first: 60, after: $cursor, ownerAffiliations: $owner_affiliation) {
                edges {
                    node {
                        ... on Repository {
                            nameWithOwner
                            defaultBranchRef {
                                target {
                                    ... on Commit { history { totalCount } }
                                }
                            }
                        }
                    }
                }
                pageInfo { endCursor hasNextPage }
            }
        }
    }'''
    variables = {'owner_affiliation': owner_affiliation, 'login': USER_NAME, 'cursor': cursor}
    req = simple_request(loc_query.__name__, query, variables)
    page = req.json()['data']['user']['repositories']
    if page['pageInfo']['hasNextPage']:
        edges += page['edges']
        return loc_query(owner_affiliation, comment_size, force_cache, page['pageInfo']['endCursor'], edges)
    return cache_builder(edges + page['edges'], comment_size, force_cache)


def cache_builder(edges, comment_size, force_cache, loc_add=0, loc_del=0):
    cached = True
    filename = 'cache/' + hashlib.sha256(USER_NAME.encode()).hexdigest() + '.txt'
    try:
        with open(filename, 'r') as f:
            data = f.readlines()
    except FileNotFoundError:
        data = ['This line is a comment block.\n'] * comment_size if comment_size > 0 else []
        with open(filename, 'w') as f:
            f.writelines(data)

    if len(data) - comment_size != len(edges) or force_cache:
        cached = False
        flush_cache(edges, filename, comment_size)
        with open(filename, 'r') as f:
            data = f.readlines()

    cache_comment = data[:comment_size]
    data = data[comment_size:]

    for i, edge in enumerate(edges):
        repo_hash, commit_count, *_ = data[i].split()
        expected_hash = hashlib.sha256(edge['node']['nameWithOwner'].encode()).hexdigest()
        if repo_hash == expected_hash:
            try:
                branch = edge['node']['defaultBranchRef']
                actual_commits = branch['target']['history']['totalCount']
                if int(commit_count) != actual_commits:
                    owner, repo_name = edge['node']['nameWithOwner'].split('/')
                    loc = recursive_loc(owner, repo_name, data, cache_comment)
                    data[i] = (
                        f'{repo_hash} {actual_commits} {loc[2]} {loc[0]} {loc[1]}\n'
                    )
            except TypeError:
                data[i] = repo_hash + ' 0 0 0 0\n'

    with open(filename, 'w') as f:
        f.writelines(cache_comment)
        f.writelines(data)

    for line in data:
        parts = line.split()
        loc_add += int(parts[3])
        loc_del += int(parts[4])

    return [loc_add, loc_del, loc_add - loc_del, cached]


def flush_cache(edges, filename, comment_size):
    with open(filename, 'r') as f:
        data = f.readlines()[:comment_size] if comment_size > 0 else []
    with open(filename, 'w') as f:
        f.writelines(data)
        for node in edges:
            f.write(hashlib.sha256(node['node']['nameWithOwner'].encode()).hexdigest() + ' 0 0 0 0\n')


def recursive_loc(owner, repo_name, data, cache_comment, addition_total=0, deletion_total=0, my_commits=0, cursor=None):
    query_count('recursive_loc')
    query = '''
    query($repo_name: String!, $owner: String!, $cursor: String) {
        repository(name: $repo_name, owner: $owner) {
            defaultBranchRef {
                target {
                    ... on Commit {
                        history(first: 100, after: $cursor) {
                            totalCount
                            edges {
                                node {
                                    ... on Commit { committedDate }
                                    author { user { id } }
                                    deletions
                                    additions
                                }
                            }
                            pageInfo { endCursor hasNextPage }
                        }
                    }
                }
            }
        }
    }'''
    variables = {'repo_name': repo_name, 'owner': owner, 'cursor': cursor}
    req = _http_request(
        'POST',
        'https://api.github.com/graphql',
        json={'query': query, 'variables': variables},
        headers=HEADERS,
        timeout=30,
    )
    if req.status_code == 200:
        branch = req.json()['data']['repository']['defaultBranchRef']
        if branch is not None:
            return loc_counter_one_repo(
                owner, repo_name, data, cache_comment,
                branch['target']['history'], addition_total, deletion_total, my_commits,
            )
        return 0, 0, 0
    force_close_file(data, cache_comment)
    if req.status_code == 403:
        raise Exception('Rate limit hit — anti-abuse limit triggered')
    raise Exception('recursive_loc failed', req.status_code, req.text, QUERY_COUNT)


def loc_counter_one_repo(owner, repo_name, data, cache_comment, history, addition_total, deletion_total, my_commits):
    for node in history['edges']:
        if (node['node'].get('author') or {}).get('user') == OWNER_ID:
            my_commits += 1
            addition_total += node['node']['additions']
            deletion_total += node['node']['deletions']
    if not history['edges'] or not history['pageInfo']['hasNextPage']:
        return addition_total, deletion_total, my_commits
    return recursive_loc(
        owner, repo_name, data, cache_comment,
        addition_total, deletion_total, my_commits,
        history['pageInfo']['endCursor'],
    )


def commit_counter(comment_size):
    total = 0
    filename = 'cache/' + hashlib.sha256(USER_NAME.encode()).hexdigest() + '.txt'
    with open(filename, 'r') as f:
        data = f.readlines()[comment_size:]
    for line in data:
        total += int(line.split()[2])
    return total


def force_close_file(data, cache_comment):
    filename = 'cache/' + hashlib.sha256(USER_NAME.encode()).hexdigest() + '.txt'
    with open(filename, 'w') as f:
        f.writelines(cache_comment)
        f.writelines(data)
    print('Partial data saved to', filename, 'before crash.')


# ── Entry point ───────────────────────────────────────────────────────────────

def main(out_dir='.'):
    global OWNER_ID
    init_env()

    print('Calculation times:')
    fallback = demo_stats()

    user_data, user_time = perf_counter(user_getter, USER_NAME)
    OWNER_ID, acc_date = user_data
    formatter('account data', user_time)

    total_loc, loc_time = perf_counter(loc_query, ['OWNER', 'COLLABORATOR', 'ORGANIZATION_MEMBER'], 7)
    formatter('LOC (cached)' if total_loc[-1] else 'LOC (no cache)', loc_time)

    commit_data, commit_time = perf_counter(commit_counter, 7)
    star_data, star_time = perf_counter(graph_repos_stars, 'stars', ['OWNER'])
    repo_data, repo_time = perf_counter(graph_repos_stars, 'repos', ['OWNER'])
    contrib_data, contrib_time = perf_counter(graph_repos_stars, 'repos', ['OWNER', 'COLLABORATOR', 'ORGANIZATION_MEMBER'])
    follower_data, follower_time = perf_counter(follower_getter, USER_NAME)

    try:
        languages, lang_time = perf_counter(languages_getter, USER_NAME)
        formatter('languages', lang_time)
    except Exception as exc:
        print('   languages fallback:', exc)
        languages = fallback['languages']

    try:
        featured = PROFILE_CONFIG.get('featured_projects') or []
        projects, proj_time = perf_counter(projects_getter, USER_NAME, featured)
        formatter('projects', proj_time)
    except Exception as exc:
        print('   projects fallback:', exc)
        projects = fallback['projects']

    try:
        recent, rec_time = perf_counter(recent_events_getter, USER_NAME)
        formatter('recent events', rec_time)
    except Exception as exc:
        print('   recent fallback:', exc)
        recent = fallback['recent']

    stats = {
        'repos': repo_data,
        'contributed': contrib_data,
        'stars': star_data,
        'commits': commit_data,
        'followers': follower_data,
        'loc_add': total_loc[0],
        'loc_del': total_loc[1],
        'loc_net': total_loc[2],
        'languages': languages or fallback['languages'],
        'projects': projects or fallback['projects'],
        'recent': recent or fallback['recent'],
        'sync_utc': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
    }

    write_svgs(stats, out_dir)
    print('Updated dark.svg and light.svg cleanly.')

    print('Total GitHub GraphQL/REST API calls:', '{:>3}'.format(sum(QUERY_COUNT.values())))
    for fn, count in QUERY_COUNT.items():
        print('{:<28}'.format('   ' + fn + ':'), '{:>6}'.format(count))


if __name__ == '__main__':
    try:
        main('.')
    except RuntimeError as err:
        print(f'Error: {err}', file=sys.stderr)
        sys.exit(1)
