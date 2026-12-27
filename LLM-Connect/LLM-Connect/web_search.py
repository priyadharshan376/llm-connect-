"""Search public web pages using Bing RSS and extract short readable excerpts."""
import http.client
import ipaddress
import json
import re
import socket
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser


class PageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'nav', 'footer', 'noscript', 'svg', 'header'):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'nav', 'footer', 'noscript', 'svg', 'header') and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())

    def text(self):
        return ' '.join(' '.join(self.parts).split())


def plain(text):
    parser = PageText()
    parser.feed(text or '')
    return parser.text()


class PublicHTTPS(http.client.HTTPSConnection):
    """Connect to a validated public address while preserving TLS hostname checks."""
    def connect(self):
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(item[4][0] for item in addresses))
        if not ips or any(not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast for ip in ips):
            raise ValueError('Private or non-public addresses are not allowed.')
        last_error = None
        for ip in ips:
            try:
                sock = socket.create_connection((ip, 443), self.timeout)
                self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
                return
            except OSError as exc:
                last_error = exc
                if 'sock' in locals():
                    sock.close()
        raise OSError('Cannot connect to public page') from last_error


def read_page(url, redirects=2, limit=2400):
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password or parts.port not in (None, 80, 443):
            return ''
        conn = PublicHTTPS(parts.hostname, timeout=7, context=ssl.create_default_context())
        try:
            path = urllib.parse.urlunsplit(('', '', parts.path or '/', parts.query, ''))
            conn.request('GET', path, headers={'User-Agent': 'Ultron/1.0 (public page reader)', 'Accept': 'text/html,text/plain'})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308) and redirects:
                location = response.getheader('Location')
                return read_page(urllib.parse.urljoin(url, location), redirects - 1, limit) if location else ''
            content_type = response.getheader('Content-Type', '').lower()
            if response.status != 200 or not any(t in content_type for t in ('text/html', 'text/plain', 'application/xhtml+xml')):
                return ''
            raw = response.read(180_000)
            charset = response.headers.get_content_charset() or 'utf-8'
            try:
                text = raw.decode(charset, errors='replace')
            except LookupError:
                text = raw.decode('utf-8', errors='replace')
            return (plain(text) if 'html' in content_type else ' '.join(text.split()))[:limit]
        finally:
            conn.close()
    except (OSError, ValueError, http.client.HTTPException):
        return ''


STOP_WORDS = set('what are is the a an of for to in on with and or how why does do can '
                 'please tell me about cite sources source explain latest newest current '
                 'recent new features feature version versions stable release releases released '
                 'today official verify using explain three links'.split())


def query_terms(query):
    words = [w.strip('.') for w in re.findall(r'[\w+#.]+', query.lower())]
    return list(dict.fromkeys(w for w in words if len(w) > 2 and w not in STOP_WORDS))


def fetch_results(query):
    url = 'https://www.bing.com/search?' + urllib.parse.urlencode(
        {'format': 'rss', 'q': query, 'setlang': 'en-US', 'adlt': 'strict'})
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(request, timeout=15) as response:
        raw = response.read(500_000)
    root = ET.fromstring(raw)
    results = []
    for item in root.findall('.//item')[:15]:
        link = (item.findtext('link') or '').strip()
        parsed = urllib.parse.urlsplit(link)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
            continue
        results.append({'title': plain(item.findtext('title'))[:200], 'url': link,
                        'snippet': plain(item.findtext('description'))[:600]})
    return results


def encyclopedia_results(query):
    """Supplement weak search results with relevant public encyclopedia pages."""
    url = 'https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode({
        'action': 'query', 'list': 'search', 'srsearch': query, 'srlimit': 5,
        'srnamespace': 0, 'format': 'json'})
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Ultron/1.0 local research assistant'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read(100_000))
        return [{'title': item['title'],
                 'url': 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(item['title'].replace(' ', '_')),
                 'snippet': plain(item.get('snippet', ''))[:600]}
                for item in data.get('query', {}).get('search', [])]
    except (OSError, ValueError, KeyError):
        return []


def search(query):
    query = query.strip()
    if not query or len(query) > 300:
        raise ValueError('Enter a search query of 1–300 characters.')
    # Search the question itself, leaving answer-format instructions for the model.
    question = query.split('?', 1)[0] if '?' in query else query
    simplified = re.sub(r'(?i)\b(?:please\s+)?(?:cite|include|provide|show)\s+(?:the\s+)?(?:sources|links|source links)\b', '', question)
    simplified = re.sub(r'(?i)\b(?:what are|what is|tell me about|explain)\b', '', simplified)
    simplified = re.sub(r'(?i)\b(?:released today|as of today|today)\b', '', simplified)
    simplified = ' '.join(simplified.strip(' .?!').split())
    terms = query_terms(simplified)
    try:
        candidates = fetch_results(simplified or query)
    except (OSError, ET.ParseError, ValueError):
        candidates = []
    temporal = bool(re.search(r'\b(latest|current|newest|recent)\b', query, re.I))
    if temporal or not candidates:
        candidates = encyclopedia_results(simplified or query) + candidates
    if terms:
        def matches(item):
            title = item['title'].lower()
            text = title + ' ' + item['snippet'].lower()
            found = sum(bool(re.search(r'(?<!\w)' + re.escape(t) + r'(?!\w)', text)) for t in terms)
            title_hits = sum(bool(re.search(r'(?<!\w)' + re.escape(t) + r'(?!\w)', title)) for t in terms)
            history_hit = int(temporal and 'version history' in title)
            return found, history_hit, title_hits
        candidates = [r for r in candidates if matches(r)[0] >= max(1, (len(terms) + 1) // 2)]
        candidates.sort(key=matches, reverse=True)
    results = candidates[:5]
    # Read a short excerpt when the site permits it. Search snippets remain available on failure.
    with ThreadPoolExecutor(max_workers=3) as pool:
        for item, excerpt in zip(results[:3], pool.map(read_page, [r['url'] for r in results[:3]])):
            item['excerpt'] = excerpt
    # For current Java release questions, verify the discovered version against
    # Oracle's release notes before presenting it as a primary source.
    if temporal and re.search(r'\b(java|jdk)\b', query, re.I):
        for item in results:
            version = re.search(r'\bJava (\d{1,2}) was released\b', item.get('excerpt', ''))
            if not version:
                continue
            number = int(version.group(1))
            if not 8 <= number <= 99:
                continue
            url = f'https://www.oracle.com/java/technologies/javase/{number}-relnote-issues.html'
            excerpt = read_page(url, limit=16000)
            if f'JDK {number} Release Notes' in excerpt and 'Publication Date:' in excerpt:
                index = excerpt.find('Major New Functionality')
                end = excerpt.find('TOP New Features', index) if index >= 0 else -1
                start = excerpt.find('New Features This section describes')
                if index >= 0 and end > index:
                    excerpt = excerpt[:600] + ' ... ' + excerpt[index:end][:3300]
                elif start >= 0:
                    excerpt = excerpt[:700] + ' ... ' + excerpt[start:start + 3600]
                else:
                    excerpt = excerpt[:4400]
                return [{'title': f'Oracle JDK {number} Release Notes', 'url': url,
                         'snippet': f'Official Oracle release notes for JDK {number}.',
                         'excerpt': excerpt}, item]
    return results
