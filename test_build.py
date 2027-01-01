"""Offline regression checks. No network call, saved data or API key is required."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build as b

DATE=dt.date
def row(name):
    return next(r for r in b.SCHEMA if r['id']==name)

def sample():
    # Artificial data exercise rules in memory only.
    day=DATE(2025,3,21)
    raw={sid:{} for sid in b.IDS}
    for r in b.SCHEMA:
        for sid in r['sid'].split(','):
            for i in range(38):
                before=(day-dt.timedelta(days=i) if r['freq']=='D' else
                        day-dt.timedelta(days=7*i) if r['freq']=='W' else
                        DATE(day.year-i-1,1,1) if r['freq']=='A' else
                        b.shift(day,-3-3*i) if r['freq']=='Q' else b.shift(day,-1-i))
                raw[sid][before.isoformat()]=4.0-0.001*i+(0.25 if sid=='DFEDTARU' else 0)
    return dict(raw=raw,via={s:'Test' for s in b.IDS},events=[],
                fetched='2025-03-21T12:00:00-04:00',archived=False)

class Calculations(unittest.TestCase):
    def test_annualized_gdp(self):
        r=row('gdp')
        t=DATE(2025,1,1)
        result=b.transform(r,{r['sid']:{DATE(2024,10,1):100,t:101}})
        self.assertAlmostEqual(result[t],(1.01**4-1)*100)
    def test_calendar_gap(self):
        r=row('cpi')
        current=DATE(2025,4,1)
        raw={r['sid']:{DATE(2024,3,1):100,DATE(2025,3,1):104,current:107}}
        m,s=b.calc_metric(r,raw,{},DATE(2025,5,7))
        self.assertNotIn(current,s)
        self.assertEqual(m['status'],'late')
        self.assertAlmostEqual(m['value'],4.0)
    def test_spread_uses_matched_dates(self):
        a,c=row('curve')['sid'].split(',')
        d,e=DATE(2025,3,10),DATE(2025,3,11)
        h=b.transform(row('curve'),{a:{d:4.25,e:4.1},c:{d:4.0}})
        self.assertEqual(h,{d:25.0})
    def test_source_fallback(self):
        csv='observation_date,UNRATE\n2025-01-01,4.0\n2025-02-01,.\n2025-03-01,NaN\n2026-04-01,3.5\n'
        with patch.object(b,'fetch',side_effect=[OSError('API unavailable'),csv]):
            obs,src=b.fred_series('UNRATE',DATE(2025,3,20),'placeholder')
        self.assertEqual(src,'FRED CSV')
        self.assertEqual(obs,{'2025-01-01':4.0})
    def test_schedule(self):
        now=dt.datetime(2025,3,20,10,0,tzinfo=b.EAST)
        ev=[['2025-03-20','jobs','08:30',b.BLSCAL],
            ['2025-03-21','ppi','',b.FCAL],
            ['2025-03-21','ppi','08:30',b.BLSCAL],
            ['2025-03-21','gdp','09:00','https://example.org/']]
        actual=b.event_list(ev,now)
        self.assertEqual([(e['kind'],e['time']) for e in actual],[('ppi','08:30')])

class Publication(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.path=Path(self.t.name)
        self.m=b.build(sample())
    def test_protected_output(self):
        b.check(self.m)
        with patch.dict(os.environ,{'FRED_API_KEY':'unit-test-value-only'}):
            b.publish(self.m,self.path)
        self.assertEqual({'index.html','robots.txt','updated.json'},{p.name for p in self.path.iterdir()})
        html=(self.path/'index.html').read_text()
        self.assertNotIn('unit-test-value-only',html)
        self.assertIn('checkForUpdate()',html)
        self.assertEqual(len(self.m['metrics']),55)
        self.assertEqual(len(self.m['markets']['rows']),26)
        with self.assertRaises(ValueError):
            b.publish(dict(self.m,archived=True),self.path)
        self.assertEqual(html,(self.path/'index.html').read_text())
    def test_incomplete(self):
        with self.assertRaises(ValueError):b.check(dict(self.m,good=10))
        self.m['metrics']['jobs']['status']='late'
        with self.assertRaises(ValueError):b.check(self.m)
        a=sample()
        a['raw']={}
        with self.assertRaises(ValueError):b.check(b.build(a))
    def test_monthly_readings(self):
        self.assertTrue(b.attach_history(self.m,self.path))
        record=b.month_record(self.m)
        self.assertEqual(len(record['readings']),8)
        (self.path/'history').mkdir()
        (self.path/'history'/'2025-03.json').write_text(json.dumps(record))
        later=dict(self.m,updatedAt='2025-03-22T12:00:00-04:00',asof='2025-03-22')
        self.assertFalse(b.attach_history(later,self.path))
        self.assertEqual(later['baseline']['asof'],'2025-03-21')
        self.assertIn('gdp',later['baseline']['readings'])

class MacroReport(unittest.TestCase):
    def test_score_endpoints_and_missing_data(self):
        for endpoint,total in [(2,0),(3,100)]:
            m={row[0]:dict(status='ok',value=row[endpoint]) for row in b.FACTORS}
            m['pce']['value']+=2
            self.assertEqual(b.conditions(m)['score'],total)
            m['pce']['value']=4-m['pce']['value']
            self.assertEqual(b.conditions(m)['score'],total)
        m['vix']['status']='late'
        self.assertIsNone(b.conditions(m)['score'])
        self.assertIsNone(b.conditions(m)['rows'][-1]['score'])

    def test_sector_alignment(self):
        a=sample()
        a['raw']['USCONS']={'2025-02-01':103,'2024-11-01':100,'2024-02-01':90}
        a['raw']['USINFO']={'2025-01-01':101,'2024-12-01':100}
        m=b.build(a)
        self.assertEqual([row['sid'] for row in m['industries']],['USCONS'])
        rates=m['industries'][0]['rates']
        self.assertAlmostEqual(rates['3']['rate'],3)
        self.assertEqual(rates['12']['jobs'],13)
        self.assertNotIn('1',rates)
        self.assertFalse(m['recession']['current'])

    def test_sahm_lag(self):
        a=sample()
        a['raw']['SAHMREALTIME']={'2025-01-01':0.50}
        self.assertFalse(b.build(a)['recession']['current'])
        a['raw']['SAHMREALTIME']['2025-02-01']=-0.03
        result=b.build(a)['recession']
        self.assertTrue(result['current'])
        self.assertEqual(result['value'],-0.03)


if __name__=='__main__':unittest.main()
