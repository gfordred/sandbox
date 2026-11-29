"""Insert blackswan data.txt into the page template and write the publishable page.
Usage: python blackswan/splice.py DATA.txt OUT.html [TEMPLATE=blackswan/index.html]
Fails (exit 1) if the data looks wrong, so a bad feed never reaches the live page."""
import sys, datetime as dt, re
data_p, out_p = sys.argv[1], sys.argv[2]
tpl_p = sys.argv[3] if len(sys.argv) > 3 else 'blackswan/index.html'
data = open(data_p).read().strip()
lines = data.split('\n')
assert len(lines) == 14, f'expected 14 indices, got {len(lines)}'
assert '<' not in data
today = (dt.date.today() - dt.date(1970, 1, 1)).days
last = max(int(l.split('|')[4]) for l in lines)
for l in lines:
    f = l.split('|'); assert len(f) == 14, f[0]
    assert int(f[13]) > 4000, f'{f[0]} too short'
print('latest close', dt.date(1970, 1, 1) + dt.timedelta(days=last), 'age days', today - last)
assert today - last <= 6, 'data is stale'
h = open(tpl_p).read()
h2, n = re.subn(r'(<script type="text/plain" id="dat">\n).*?(\n</script>)', lambda m: m.group(1) + data + m.group(2), h, flags=re.S)
assert n == 1
open(out_p, 'w').write(h2)
