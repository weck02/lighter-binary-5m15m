import argparse
import numpy as np
import pandas as pd
from statistics import NormalDist

SEC = 365 * 24 * 3600
ppf = np.vectorize(NormalDist().inv_cdf)
cdf = np.vectorize(NormalDist().cdf)


def load(p5, p15):
    d = pd.concat([pd.read_csv(p5), pd.read_csv(p15)], ignore_index=True)
    d['ts_utc'] = pd.to_datetime(d.ts_utc)
    d['asset'] = d.tag.str.split('-').str[0]
    d['tf'] = d.tag.str.extract(r'(\d+)m')[0].astype(int)
    d = d[(d.bid > 0) & (d.ask > 0)]
    return d.sort_values('ts_utc').reset_index(drop=True)


def pair(d, tol):
    a5 = d[d.tf == 5].drop(columns='tf')
    a15 = d[(d.tf == 15) & (d.since >= 600)].drop(columns='tf')
    p = pd.merge_asof(a5, a15, on='ts_utc', by='asset', tolerance=pd.Timedelta(seconds=tol),
                      direction='backward', suffixes=('_5', '_15'))
    p = p.dropna(subset=['bid_15'])
    return p[(p.since_15 - 600 - p.since_5).abs() < tol + 2].copy()


def implied_vol(px, k, m, since):
    t = np.maximum(300 - since, 1) / SEC
    dd = ppf(np.clip(m, 0.05, 0.95))
    v = np.abs(np.log(px / k)) / (np.abs(dd) * np.sqrt(t))
    return np.where(np.abs(dd) < 0.1, np.nan, v)


def add_edges(p, fee):
    lo = (p.strike_15 < p.strike_5).values
    hi = (p.strike_15 > p.strike_5).values
    e = np.where(lo, p.bid_5 - p.ask_15, np.where(hi, p.bid_15 - p.ask_5, np.nan)) - fee
    p['edge'] = e
    p['legs'] = np.where(lo, 'YES15+NO5', 'YES5+NO15')
    p['m5'] = (p.bid_5 + p.ask_5) / 2
    p['m15'] = (p.bid_15 + p.ask_15) / 2
    p['iv5'] = implied_vol(p.px_5.values, p.strike_5.values, p.m5.values, p.since_5.values)
    p['iv15'] = implied_vol(p.px_5.values, p.strike_15.values, p.m15.values, p.since_5.values)
    p['ivratio'] = p.iv15 / p.iv5
    return p


def settles(paths):
    out = {}
    for path in paths:
        w = pd.read_csv(path, header=None).iloc[:, :5]
        for _, r in w.iterrows():
            try:
                out[(r[1], int(r[2]))] = float(r[4])
            except (TypeError, ValueError):
                continue
    return out


def rv_test(p, st, thr):
    p = p[(p.since_5 >= 30) & (p.since_5 <= 240)].copy()
    sig = p[['iv5', 'iv15']].mean(axis=1)
    p = p[(sig > 0.02) & (sig < 3)]
    sig = sig[p.index]
    sq = sig * np.sqrt(np.maximum(300 - p.since_5, 1) / SEC)
    p['f5'] = cdf((np.log(p.px_5 / p.strike_5) / sq).values)
    p['f15'] = cdf((np.log(p.px_5 / p.strike_15) / sq).values)
    rows = []
    for s in ('5', '15'):
        seen = set()
        for _, r in p.iterrows():
            key = (r.asset, int(r['mid_15']), s)
            if key in seen:
                continue
            f, bid, ask = r['f' + s], r['bid_' + s], r['ask_' + s]
            sett = st.get((r['tag_' + s], int(r['mid_' + s])))
            if sett is None:
                continue
            yes = 1.0 if sett >= r['strike_' + s] else 0.0
            if f - ask >= thr:
                rows.append((r.asset, s, 'YES', yes - ask))
            elif bid - f >= thr:
                rows.append((r.asset, s, 'NO', (1 - yes) - (1 - bid)))
            else:
                continue
            seen.add(key)
    return pd.DataFrame(rows, columns=['asset', 'mkt', 'side', 'pnl'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book5', default='paper5m_book3.csv')
    ap.add_argument('--book15', default='paper_book3.csv')
    ap.add_argument('--win5', default='paper5m_windows.csv')
    ap.add_argument('--win15', default='paper_windows.csv')
    ap.add_argument('--fee', type=float, default=0.0)
    ap.add_argument('--tol', type=float, default=10.0)
    ap.add_argument('--thr', type=float, default=0.05)
    a = ap.parse_args()
    p = add_edges(pair(load(a.book5, a.book15), a.tol), a.fee)
    if p.empty:
        print('no overlapping 5m/15m rows in the last 5 minutes of 15m windows')
        return
    v = p[p.edge > 0]
    print('paired rows', len(p), 'windows', p.groupby(['asset', 'mid_15']).ngroups)
    print('violations', len(v), 'windows with violation', v.groupby(['asset', 'mid_15']).ngroups)
    if len(v):
        print('locked edge/contract mean', round(v.edge.mean(), 4), 'max', round(v.edge.max(), 4))
    print('median iv15/iv5', round(p.ivratio.median(), 3), 'share |ratio-1|>0.3', round((np.abs(p.ivratio - 1) > 0.3).mean(), 3))
    print(p.groupby('asset').ivratio.median().round(3))
    t = rv_test(p, settles([a.win5, a.win15]), a.thr)
    if t.empty:
        print('relative value test: no trades')
        return
    n = len(t)
    print('relative value test n', n, 'mean', round(t.pnl.mean(), 3), 'se', round(t.pnl.std() / np.sqrt(n), 3), 'wins', round((t.pnl > 0).mean(), 2))
    print(t.groupby(['mkt', 'side']).pnl.agg(['count', 'mean']).round(3))


if __name__ == '__main__':
    main()
