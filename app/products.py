"""Reads a furniture product page: name, image, price and dimensions. Plain code (no AI): schema.org Product data,
Open Graph tags, and dimension patterns like 84"W x 38"D x 30"H or 'Width: 84 in'. Some retailers block automated
reads; then the caller supplies the dimensions (or Claude reads the page through the connector)."""
import html, json, re
import urllib.request, urllib.error

UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36',
      'Accept': 'text/html,application/xhtml+xml', 'Accept-Language': 'en-US,en;q=0.9'}

def _num(s):
    s = s.strip().replace('″', '').replace('"', '')
    m = re.match(r'(\d+)\s*[-\s]\s*(\d+)/(\d+)', s)
    if m: return int(m.group(1)) + int(m.group(2)) / int(m.group(3))
    m = re.match(r'(\d+)/(\d+)', s)
    if m: return int(m.group(1)) / int(m.group(2))
    return float(re.match(r'\d+(?:\.\d+)?', s).group(0))

def _to_in(v, unit):
    unit = (unit or 'in').lower()
    if unit.startswith('cm'): return round(v / 2.54, 1)
    if unit.startswith('mm'): return round(v / 25.4, 1)
    if unit.startswith('ft') or unit in ("'",): return round(v * 12, 1)
    if unit.startswith('m') and not unit.startswith('mm'): return round(v * 39.37, 1)
    return round(v, 1)

NUM = r'(\d+(?:\.\d+)?(?:\s*[-\s]\s*\d+/\d+)?)'
UNIT = r'\s*(in(?:ches|\.)?|"|″|cm|mm)?'
def parse_dims(text):
    t = html.unescape(text)
    # 84"W x 38"D x 30"H  /  84 W x 38 D x 30 H  /  W 84 x D 38 x H 30
    for pat in (NUM + UNIT + r'\s*([WDHL])\b[^\dx×]{0,6}[x×]\s*' + NUM + UNIT + r'\s*([WDHL])\b(?:[^\dx×]{0,6}[x×]\s*' + NUM + UNIT + r'\s*([WDHL])\b)?',
                r'\b([WDHL])\s*:?\s*' + NUM + UNIT + r'[^\dx×]{0,6}[x×]\s*([WDHL])\s*:?\s*' + NUM + UNIT + r'(?:[^\dx×]{0,6}[x×]\s*([WDHL])\s*:?\s*' + NUM + UNIT + r')?'):
        m = re.search(pat, t, re.I)
        if m:
            g = m.groups(); out = {}
            if pat.startswith(NUM):
                trip = [(g[0], g[1], g[2]), (g[3], g[4], g[5]), (g[6], g[7], g[8])]
                for v, u, k in trip:
                    if v and k: out[k.upper()] = _to_in(_num(v), u)
            else:
                trip = [(g[0], g[1], g[2]), (g[3], g[4], g[5]), (g[6], g[7], g[8])]
                for k, v, u in trip:
                    if v and k: out[k.upper()] = _to_in(_num(v), u)
            if 'L' in out and 'W' not in out: out['W'] = out.pop('L')
            if 'W' in out and 'D' in out: return {'width_in': out['W'], 'depth_in': out['D'], 'height_in': out.get('H')}
    # Width: 84" ... Depth: 38" ... Height: 30"
    # Ignore part sizes ("arm width of 3\"", "seat depth 22\"", "drawer width", "8.5' L cord"): only the whole piece counts.
    PART = r'(?:arm|seat|back|drawer|cushion|leg|cord|shelf|interior|opening|clearance|frame|top|panel|door|handle|footrest|headrest|base)'
    got = {}
    for k, key in (('width', 'width_in'), ('depth', 'depth_in'), ('height', 'height_in'), ('length', 'width_in')):
        best = None
        for m in re.finditer(r'\b(overall\s+|product\s+)?' + k + r'\b[^\d]{0,20}' + NUM + UNIT, t, re.I):
            before = t[max(0, m.start() - 14):m.start()]
            if re.search(PART + r'\W{0,3}$', before, re.I): continue
            v = _to_in(_num(m.group(2)), m.group(3)); score = (1 if m.group(1) else 0, v)
            if best is None or score > best[0]: best = (score, v)
        if best and key not in got: got[key] = best[1]
    if 'width_in' in got and 'depth_in' in got: return got
    return None

def _jsonld_products(doc):
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', doc, re.S | re.I):
        try: data = json.loads(m.group(1).strip())
        except Exception: continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            d = stack.pop()
            if isinstance(d, dict):
                if '@graph' in d: stack.extend(d['@graph'])
                t = d.get('@type'); t = t if isinstance(t, list) else [t]
                if 'Product' in t or 'ProductGroup' in t: yield d

def _qv(v):
    if isinstance(v, dict):
        try: return _to_in(float(v.get('value')), {'INH': 'in', 'CMT': 'cm', 'MMT': 'mm'}.get(v.get('unitCode'), v.get('unitText') or 'in'))
        except Exception: return None
    if isinstance(v, str):
        m = re.match(NUM + UNIT, v.strip())
        return _to_in(_num(m.group(1)), m.group(2)) if m else None
    return None

def read_product(url, timeout=12):
    info = {'url': url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            doc = r.read(3_000_000).decode(r.headers.get_content_charset() or 'utf-8', 'replace')
    except urllib.error.HTTPError as e:
        info['error'] = f'the store returned {e.code} (it may block automated reads)'; return info
    except Exception as e:
        info['error'] = f'could not open the page ({type(e).__name__})'; return info
    for p in _jsonld_products(doc):
        info.setdefault('name', p.get('name'))
        img = p.get('image'); info.setdefault('image', img[0] if isinstance(img, list) and img else (img.get('url') if isinstance(img, dict) else img))
        off = p.get('offers'); off = off[0] if isinstance(off, list) and off else off
        if isinstance(off, dict) and off.get('price'): info.setdefault('price', f"{off.get('priceCurrency', '')} {off['price']}".strip())
        w, d, h = _qv(p.get('width')), _qv(p.get('depth')), _qv(p.get('height'))
        if w and d: info.update({'width_in': w, 'depth_in': d, 'height_in': h})
        if p.get('color'): info.setdefault('color_name', p['color'])
    def meta(prop):
        m = re.search(r'<meta[^>]+(?:property|name)=["\']' + prop + r'["\'][^>]+content=["\']([^"\']+)', doc, re.I) or \
            re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']' + prop, doc, re.I)
        return html.unescape(m.group(1)) if m else None
    info['name'] = info.get('name') or meta('og:title') or (re.search(r'<title>(.*?)</title>', doc, re.S | re.I) or [None, None])[1]
    info['image'] = info.get('image') or meta('og:image')
    if not info.get('width_in'):
        text = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', doc, flags=re.S | re.I)
        text = re.sub(r'<[^>]+>', ' ', text)
        d = parse_dims(text) or parse_dims(doc)
        if d: info.update(d)
    if info.get('name'): info['name'] = re.sub(r'\s+', ' ', info['name']).strip()[:120]
    return info
