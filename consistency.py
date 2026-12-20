import sys
import numpy as np
import pandas as pd
from statistics import NormalDist

FEE = 0.0
SEC = 365 * 24 * 3600
ppf = np.vectorize(NormalDist().inv_cdf)


def load(path):
    df = pd.read_csv(path, parse_dates=['ts_utc'])
    df['asset'] = df.tag.str.split('-').str[0]
    df['tf'] = df.tag.str.extract(r'(\d+)m')[0].astype(int)
    return df[(df.bid > 0) & (df.ask > 0)].sort_values('ts_utc')


def pair(df):
    a5 = df[df.tf == 5].drop(columns='tf')
    a15 = df[df.tf == 15].drop(columns='tf')
    p = pd.merge_asof(a5, a15, on='ts_utc', by='asset', tolerance=pd.Timedelta('2s'), suffixes=('_5', '_15'))
    p = p.dropna(subset=['bid_15'])
    return p[(p.since_15 >= 600) & (p.since_15 <= 870)].copy()


def implied_vol(S, K, m, since):
    T = np.maximum(300 - since, 1) / SEC
    m = np.clip(m, 0.1, 0.9)
    d = ppf(m)
    iv = np.abs(np.log(S / K)) / (np.abs(d) * np.sqrt(T))
    return np.where(np.abs(d) < 0.1, np.nan, iv)


def main(path):
    p = pair(load(path))
    if p.empty:
        print('no overlapping 5m/15m rows in last window')
        return
    p['edge1'] = np.where(p.strike_15 < p.strike_5, p.bid_5 - p.ask_15 - FEE, np.nan)
    p['edge2'] = np.where(p.strike_15 > p.strike_5, p.bid_15 - p.ask_5 - FEE, np.nan)
    p['edge'] = p[['edge1', 'edge2']].max(axis=1)
    p['m5'] = (p.bid_5 + p.ask_5) / 2
    p['m15'] = (p.bid_15 + p.ask_15) / 2
    p['iv5'] = implied_vol(p.px_candle_5.values, p.strike_5.values, p.m5.values, p.since_5.values)
    p['iv15'] = implied_vol(p.px_candle_5.values, p.strike_15.values, p.m15.values, p.since_5.values)
    p['ivratio'] = p.iv15 / p.iv5
    viol = p[p.edge > 0]
    print('rows', len(p), 'violations', len(viol), 'share', round(len(viol) / len(p), 4))
    if len(viol):
        print('windows with violation', viol.groupby(['asset', 'mid_15']).ngroups)
        print('edge per contract: mean', round(viol.edge.mean(), 4), 'max', round(viol.edge.max(), 4))
    print('median iv ratio 15m/5m', round(p.ivratio.median(), 3))
    print('share |ivratio-1|>0.3', round((np.abs(p.ivratio - 1) > 0.3).mean(), 3))
    print(p.groupby('asset').ivratio.median().round(3))


if __name__ == '__main__':
    main(sys.argv[1])
