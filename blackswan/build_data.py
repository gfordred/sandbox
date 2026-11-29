"""Build blackswan/data.txt: daily Yahoo index closes -> compact encoding used by the
"Black Swan Risk On" page (month-end path, extreme days per window, tail stats).
Run: python blackswan/build_data.py  (needs only the standard library + requests)."""
import json, math, sys, time, datetime as dt, os
import requests

TICKERS = ['^GSPC','^DJI','^IXIC','^FTSE','^GDAXI','^FCHI','^STOXX50E','^N225','^HSI','^AXJO','^GSPTSE','^J200.JO','^NSEI','^KS11']
WINDOWS = [0, 5, 10, 20, 30]
NEXT = 50
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}

def jround(x):  # JavaScript Math.round
    return math.floor(x + 0.5)

def b36(n):
    n = int(n); s = '-' if n < 0 else ''; n = abs(n)
    if n == 0: return '0'
    d = '0123456789abcdefghijklmnopqrstuvwxyz'; o = ''
    while n: n, r = divmod(n, 36); o = d[r] + o
    return s + o

def fetch(t):
    from urllib.parse import quote
    last = None
    for host in ('query1', 'query2', 'query1', 'query2'):
        url = f'https://{host}.finance.yahoo.com/v8/finance/chart/{quote(t)}?period1=-2208988800&period2={int(time.time())+86400}&interval=1d&events=history'
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200:
                res = r.json()['chart']['result'][0]
                return res
            last = f'HTTP {r.status_code}'
        except Exception as e:
            last = str(e)
        time.sleep(5)
    raise RuntimeError(f'{t}: {last}')

def daily(res):
    off = res['meta'].get('gmtoffset', 0) or 0
    ts = res['timestamp']; c = res['indicators']['quote'][0]['close']
    D, P = [], []
    pd = None
    for t, v in zip(ts, c):
        if v is None or not (v > 0): continue
        d = (t + off) // 86400
        cc = jround(v * 100)
        if pd is not None and d <= pd: continue
        if pd is not None and cc <= 0: continue
        D.append(d); P.append(cc / 100); pd = d
    return D, P

def mk(d):
    x = dt.date(1970, 1, 1) + dt.timedelta(days=d); return x.year * 12 + x.month - 1

def years_back(d, Y):
    x = dt.date(1970, 1, 1) + dt.timedelta(days=d)
    try: y = x.replace(year=x.year - Y)
    except ValueError: y = dt.date(x.year - Y, 3, 1)  # 29 Feb -> 1 Mar, as JS setUTCFullYear
    return (y - dt.date(1970, 1, 1)).days

def encode(k, ccy, D, P):
    n = len(D)
    ints = [0]; cur = mk(D[0])
    for i in range(1, n):
        m = mk(D[i])
        if m != cur: ints.append(jround(math.log(P[i-1] / P[0]) * 1000)); cur = m
    ints.append(jround(math.log(P[n-1] / P[0]) * 1000))
    md = [ints[i] - ints[i-1] for i in range(1, len(ints))]
    W = {}; ixs = {}
    for Y in WINDOWS:
        b = 0
        if Y:
            sd = years_back(D[-1], Y); b = -1
            for i in range(n):
                if D[i] <= sd: b = i
                else: break
            if b < 0: continue
        W[Y] = [D[b], n - 1 - b, jround(P[b] * 100)]
        o = sorted(range(b + 1, n), key=lambda a: P[a] / P[a-1])
        ixs[Y] = o[:NEXT] + o[-NEXT:]
    U = sorted(set(i for v in ixs.values() for i in v))
    pd = 0; xs = []
    for i in U:
        xs.append(b36(D[i] - pd) + ':' + b36(jround((P[i] / P[i-1] - 1) * 1e4))); pd = D[i]
    r = [P[i] / P[i-1] - 1 for i in range(1, n)]
    mu = sum(r) / len(r); sdv = math.sqrt(sum((v - mu) ** 2 for v in r) / (len(r) - 1))
    h = [0] * 64
    for v in r: h[max(0, min(63, math.floor((v + 0.08) / 0.0025)))] += 1
    z = [sum(1 for v in r if abs(v - mu) > kk * sdv) for kk in (3, 4, 5, 6)]
    wins = ';'.join(f'{Y}.{a}.{b_}.{c}' for Y, (a, b_, c) in W.items())
    return '|'.join([k, ccy, str(D[0]), str(jround(P[0] * 100)), str(D[-1]), str(jround(P[-1] * 100)), wins,
                     ','.join(b36(v) for v in md), ','.join(xs), ','.join(map(str, h)), ','.join(map(str, z)),
                     str(jround(mu * 1e7)), str(jround(sdv * 1e6)), str(n - 1)])

def main(out):
    lines = []
    for t in TICKERS:
        res = fetch(t)
        D, P = daily(res)
        if len(D) < 1000: raise RuntimeError(f'{t}: only {len(D)} rows')
        lines.append(encode(t, res['meta'].get('currency', ''), D, P))
        print(t, len(D), dt.date(1970,1,1)+dt.timedelta(days=D[-1]), P[-1], file=sys.stderr)
        time.sleep(1.5)
    new = '\n'.join(lines) + '\n'
    # sanity: refuse to shrink history
    if os.path.exists(out):
        old = {l.split('|')[0]: l.split('|') for l in open(out).read().strip().split('\n')}
        for l in lines:
            f = l.split('|'); o = old.get(f[0])
            if o and int(f[13]) < int(o[13]) - 5: raise RuntimeError(f'{f[0]} history shrank {o[13]} -> {f[13]}')
    open(out, 'w').write(new)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'blackswan/data.txt')
