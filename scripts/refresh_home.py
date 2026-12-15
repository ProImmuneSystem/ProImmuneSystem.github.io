#!/usr/bin/env python3
"""Mirror the news homepage while giving the root URL its own WebSite identity."""
import argparse
import json
from pathlib import Path
import re
import urllib.request

SOURCE = 'https://proimmunesystem.github.io/Immune-System/'
WEBSITE = {
    '@context': 'https://schema.org',
    '@type': 'WebSite',
    'name': '면역뉴스',
    'alternateName': 'Pro Immune System',
    'url': 'https://proimmunesystem.github.io/',
}
JSON_LD = re.compile(r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script\s*>', re.I | re.S)
SITE_NAME = re.compile(r'<meta\b[^>]*\bproperty=["\']og:site_name["\'][^>]*>', re.I)
CANONICAL = re.compile(r'<link\b[^>]*\brel=["\']canonical["\'][^>]*>', re.I)
TITLE = re.compile(r'<title\b[^>]*>(.*?)</title\s*>', re.I | re.S)

def render(body):
    if 'naver-site-verification' not in body or 'class="home-grid"' not in body or '/Immune-System/' not in body:
        raise ValueError('Unexpected homepage content; refusing to deploy')
    parts = re.split(r'</head\s*>', body, maxsplit=1, flags=re.I)
    if len(parts) != 2:
        raise ValueError('Homepage head missing')
    head, rest = parts
    canonical_before = CANONICAL.findall(head)
    if len(canonical_before) != 1:
        raise ValueError('Expected exactly one existing canonical')

    def remove_old_website(match):
        value = json.loads(match[1])
        return '' if isinstance(value, dict) and value.get('@type') == 'WebSite' else match[0]

    head = JSON_LD.sub(remove_old_website, head)
    head = SITE_NAME.sub('', head)
    title = TITLE.search(head)
    if title is None:
        head += '\n<title>면역뉴스</title>\n'
    elif not title[1].strip().startswith('면역뉴스'):
        head = TITLE.sub('<title>면역뉴스</title>', head, count=1)
    structured = json.dumps(WEBSITE, ensure_ascii=False, separators=(',', ':'))
    head = head.rstrip() + '\n<script type="application/ld+json">\n' + structured + '\n</script>\n<meta property="og:site_name" content="면역뉴스">\n'

    websites = []
    for match in JSON_LD.finditer(head):
        value = json.loads(match[1])
        if isinstance(value, dict) and value.get('@type') == 'WebSite':
            websites.append(value)
    if websites != [WEBSITE] or not TITLE.search(head)[1].startswith('면역뉴스'):
        raise ValueError('Root homepage identity validation failed')
    if len(SITE_NAME.findall(head)) != 1 or CANONICAL.findall(head) != canonical_before:
        raise ValueError('Site name duplicated or existing canonical changed')
    return head + '</head>' + rest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, help='Read a saved homepage instead of downloading it')
    parser.add_argument('--output', type=Path, default=Path('index.html'))
    args = parser.parse_args()
    if args.source:
        body = args.source.read_text(encoding='utf-8')
    else:
        request = urllib.request.Request(SOURCE, headers={'User-Agent': 'ImmuneNews-Homepage-Sync/1.0'})
        with urllib.request.urlopen(request, timeout=45) as response:
            body = response.read().decode('utf-8')
    result = render(body)
    if render(result) != result:
        raise ValueError('Root homepage identity does not survive another refresh')
    args.output.write_text(result, encoding='utf-8')
    print(json.dumps({'website': WEBSITE, 'canonical_preserved': True, 'repeat_refresh_stable': True}, ensure_ascii=False))

if __name__ == '__main__':
    main()
