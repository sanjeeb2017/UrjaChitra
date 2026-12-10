"""Dependency-free reference analytics; production dashboards consume gold/ML tables.

Functions accept chronological data. Backtests must use only observations before
the forecast origin. Missing targets are excluded, never replaced with zero.
"""
import math
import statistics
from datetime import datetime, timedelta


def seasonal_forecast(history, targets):
    """Same-slot 28d baseline, with 7/14/21d robust mean fallback."""
    observed={datetime.fromisoformat(r['interval_start_ts']):r['kwh_import'] for r in history
              if r.get('kwh_import') is not None and not r.get('is_target_withheld',False)}
    result=[]
    for target in targets:
        t=datetime.fromisoformat(target)
        lag28=observed.get(t-timedelta(days=28))
        fallback=[observed[t-timedelta(days=d)] for d in (7,14,21) if t-timedelta(days=d) in observed]
        value=lag28 if lag28 is not None else statistics.mean(fallback) if fallback else None
        result.append({'interval_start_ts':target,'forecast_kwh':value,'model_name':'seasonal_28d_fallback'})
    return result


def forecast_metrics(actual, predicted):
    pairs=[(a,p) for a,p in zip(actual,predicted) if a is not None and p is not None]
    if not pairs:return {'n':0,'mae':None,'rmse':None,'mape':None,'wape':None}
    errors=[abs(a-p) for a,p in pairs]
    nonzero=[abs((a-p)/a) for a,p in pairs if a!=0]
    denominator=sum(abs(a) for a,p in pairs)
    return {'n':len(pairs),'mae':statistics.mean(errors),
            'rmse':math.sqrt(statistics.mean(e*e for e in errors)),
            'mape':statistics.mean(nonzero)*100 if nonzero else None,
            'wape':sum(errors)/denominator*100 if denominator else None}


def detect_signals(readings, expected_slots=96, voltage_low=207, voltage_high=253):
    """Illustrative engineering thresholds; utility must approve before production."""
    valid=[r for r in readings if r.get('kwh_import') is not None]
    values=[r['kwh_import'] for r in valid]
    signals=[]
    unique={r['interval_start_ts'] for r in valid}
    if len(unique)<expected_slots:signals.append({'type':'Missing readings','severity':'Watch','detail':f'{expected_slots-len(unique)} intervals not available.'})
    if values:
        median=statistics.median(values)
        mad=statistics.median(abs(x-median) for x in values)
        threshold=median+max(6*mad,.5)
        for r in valid:
            if r['kwh_import']>threshold:signals.append({'type':'Consumption spike','severity':'Watch','at':r['interval_start_ts']})
    for r in readings:
        for phase in ('v_r','v_y','v_b'):
            v=r.get(phase)
            if v is not None and not voltage_low<=v<=voltage_high:
                signals.append({'type':'Voltage irregularity','severity':'High','at':r['interval_start_ts'],'phase':phase})
    return signals


def bill_estimate(kwh,rate_per_kwh,fixed_charge=0):
    if kwh is None or rate_per_kwh is None:return None
    return round(max(0,kwh)*rate_per_kwh+fixed_charge,2)
