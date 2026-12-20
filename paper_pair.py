import csv
import os
import sys
import time

FEE = 0.0
CUSHION = 0.02
SIZE = 5
OUT = 'pair_entries.csv'


def main(path):
    f = open(path)
    ix = {k: i for i, k in enumerate(f.readline().strip().split(','))}
    f.seek(0, 2)
    last = {}
    seen = set()
    print('paper_pair started, live only', flush=True)
    while True:
        pos = f.tell()
        line = f.readline()
        if not line or not line.endswith('\n'):
            f.seek(pos)
            time.sleep(1)
            continue
        c = line.strip().split(',')
        try:
            tag = c[ix['tag']]
            asset = tag.split('-')[0]
            tf = 15 if tag.endswith('15m') else 5
            r = dict(ts=c[ix['ts_utc']], mid=c[ix['mid']], since=float(c[ix['since']]),
                     K=float(c[ix['strike']]), bid=float(c[ix['bid']]), ask=float(c[ix['ask']]))
        except Exception:
            continue
        if r['bid'] <= 0 or r['ask'] <= 0:
            continue
        last[(asset, tf)] = r
        a, b = last.get((asset, 5)), last.get((asset, 15))
        if not a or not b or not (600 <= b['since'] <= 870):
            continue
        key = (asset, b['mid'])
        if key in seen:
            continue
        if b['K'] < a['K']:
            edge, legs = a['bid'] - b['ask'] - FEE, 'YES15+NO5'
        elif b['K'] > a['K']:
            edge, legs = b['bid'] - a['ask'] - FEE, 'YES5+NO15'
        else:
            continue
        if edge >= CUSHION:
            seen.add(key)
            row = [r['ts'], asset, b['mid'], a['mid'], legs, round(edge, 4), SIZE, a['K'], b['K']]
            new = not os.path.exists(OUT)
            with open(OUT, 'a', newline='') as o:
                w = csv.writer(o)
                if new:
                    w.writerow(['ts', 'asset', 'mid15', 'mid5', 'legs', 'locked_edge', 'size', 'K5', 'K15'])
                w.writerow(row)
            print('ENTRY', asset, b['mid'], legs, 'edge', round(edge, 3), flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
