import argparse
import csv
import os
import time


def open_tail(path):
    f = open(path)
    ix = {k: i for i, k in enumerate(f.readline().strip().split(','))}
    f.seek(0, 2)
    return f, ix


def new_rows(f, ix):
    out = []
    while True:
        pos = f.tell()
        line = f.readline()
        if not line or not line.endswith('\n'):
            f.seek(pos)
            return out
        c = line.strip().split(',')
        try:
            out.append(dict(tag=c[ix['tag']], mid=c[ix['mid']], since=float(c[ix['since']]),
                            K=float(c[ix['strike']]), bid=float(c[ix['bid']]), ask=float(c[ix['ask']]),
                            ts=c[ix['ts_utc']]))
        except (KeyError, ValueError, IndexError):
            continue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book5', default='paper5m_book3.csv')
    ap.add_argument('--book15', default='paper_book3.csv')
    ap.add_argument('--fee', type=float, default=0.0)
    ap.add_argument('--cushion', type=float, default=0.02)
    ap.add_argument('--size', type=int, default=5)
    ap.add_argument('--max-age', type=float, default=12.0)
    ap.add_argument('--out', default='pair_entries.csv')
    a = ap.parse_args()
    f5, i5 = open_tail(a.book5)
    f15, i15 = open_tail(a.book15)
    last = {}
    seen = set()
    print('paper_pair started, live only', flush=True)
    while True:
        now = time.time()
        for tf, f, ix in ((5, f5, i5), (15, f15, i15)):
            for r in new_rows(f, ix):
                if r['bid'] > 0 and r['ask'] > 0:
                    r['recv'] = now
                    last[(r['tag'].split('-')[0], tf)] = r
        for asset in {k[0] for k in last}:
            x, y = last.get((asset, 5)), last.get((asset, 15))
            if not x or not y or now - x['recv'] > a.max_age or now - y['recv'] > a.max_age:
                continue
            if abs(y['since'] - 600 - x['since']) > a.max_age or not 600 <= y['since'] <= 870:
                continue
            key = (asset, y['mid'])
            if key in seen:
                continue
            if y['K'] < x['K']:
                edge, legs = x['bid'] - y['ask'] - a.fee, 'YES15+NO5'
            elif y['K'] > x['K']:
                edge, legs = y['bid'] - x['ask'] - a.fee, 'YES5+NO15'
            else:
                continue
            if edge >= a.cushion:
                seen.add(key)
                new = not os.path.exists(a.out)
                with open(a.out, 'a', newline='') as o:
                    w = csv.writer(o)
                    if new:
                        w.writerow(['ts', 'asset', 'mid15', 'mid5', 'legs', 'locked_edge', 'size', 'K5', 'K15'])
                    w.writerow([x['ts'], asset, y['mid'], x['mid'], legs, round(edge, 4), a.size, x['K'], y['K']])
                print('ENTRY', asset, y['mid'], legs, 'edge', round(edge, 3), flush=True)
        time.sleep(1)


if __name__ == '__main__':
    main()
