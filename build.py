# Economic Intelligence | website build, Python 3.11 or newer.

# Indicator definitions
import calendar, csv, io, json, math, re, time, os, sys, statistics as stat
import urllib.request as urlrequest
import urllib.parse as urlparse
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
from html import unescape

EAST = ZoneInfo("America/New_York")
FRED = "https://fred.stlouisfed.org/series/"
TERMS = 'https://fred.stlouisfed.org/docs/api/terms_of_use.html'
TREAS = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?data=yield'
TENO = {'DGS3MO':'BC_3MONTH','DGS2':'BC_2YEAR','DGS5':'BC_5YEAR','DGS10':'BC_10YEAR','DGS30':'BC_30YEAR'}
ASSETS = {
    'SPY':'S&P 500','VTI':'U.S. stocks','IWM':'U.S. small caps','QQQ':'Nasdaq 100',
    'VEA':'Developed ex U.S.','VWO':'Emerging markets','IEF':'7–10 year Treasuries',
    'TLT':'20+ year Treasuries','TIP':'Inflation-linked bonds','LQD':'Investment grade',
    'HYG':'High yield','GLD':'Gold','DBC':'Commodity futures','VNQ':'U.S. real estate','IBIT':'Bitcoin fund'}
SECTORS = {'XLB':'Materials','XLE':'Energy','XLF':'Financials','XLI':'Industrials',
           'XLK':'Technology','XLP':'Consumer staples','XLRE':'Real estate','XLU':'Utilities',
           'XLV':'Health care','XLY':'Consumer discretionary','XLC':'Communication services'}
FUNDS = {**ASSETS, **SECTORS}
GROUPS = ['Growth','Prices','Jobs','Money & rates','Households','Business & housing',
          'Credit & risk','Trade & public finances']
# Each line contains the group, internal ID, label, source ID(s), frequency, formula,
# unit, precision, printed time basis, original provider and economic interpretation.
CATALOG = """0|gdp|Real GDP growth|GDPC1|Q|qann|%|1|Quarterly, annualized|BEA|Total U.S. output after inflation. A positive rate means output grew during that quarter. Annualizing expresses the pace over a full year.
0|gdp_y|GDP over one year|GDPC1|Q|yoy|%|2|Year over year|BEA|Compares inflation-adjusted output with the same quarter one year ago. A longer comparison smooths a single uneven quarter.
0|spend|Real consumer spending|PCEC96|M|yoy|%|2|Year over year|BEA|Household purchases after adjusting for prices. Sustained gains support demand for goods and services.
0|spend_m|Spending this month|PCEC96|M|mom|%|2|Month over month|BEA|Shows how much more or less consumers bought than a month ago after inflation. Monthly readings can be noisy.
0|industrial|Industrial output|INDPRO|M|yoy|%|2|Year over year|Federal Reserve|Real production at factories, mines and utilities. Output can grow over a year while the latest month weakens.
0|industry_m|Industrial output this month|INDPRO|M|mom|%|2|Month over month|Federal Reserve|A short-term check on production. A decline can reflect shifts in weather or inventory as well as demand.
1|cpi|CPI inflation|CPIAUCNS|M|yoy|%|1|Year over year|BLS|Change in the cost of an urban consumer basket. The 12-month comparison uses unadjusted prices, as in the BLS headline. Slower positive inflation still means higher prices.
1|cpi_m|CPI this month|CPIAUCSL|M|mom|%|2|Seasonally adjusted|BLS|Change from the previous month after usual seasonal patterns. Energy and food can drive short-lived swings.
1|core_cpi|Core CPI|CPILFESL|M|yoy|%|2|Year over year, SA|BLS|Excludes food and energy. This calculation uses seasonally adjusted levels, so published unadjusted annual growth can differ.
1|pce|PCE inflation|PCEPI|M|yoy|%|2|Year over year|BEA|Broad consumer prices including purchases made on behalf of households. The Federal Reserve targets 2% annual PCE inflation over the longer run.
1|core|Core PCE|PCEPILFE|M|yoy|%|2|Year over year|BEA|Strips out food and energy. A clue to persistent price pressure. The Fed sets its target for overall PCE.
1|core3|Recent core PCE pace|PCEPILFE|M|mann|%|2|3 months, annualized|BEA|Compounds the past three months over a full year. A pace below the annual rate suggests recent cooling, subject to volatility and base effects.
1|ppi|Commodity producer prices|PPIACO|M|yoy|%|2|Year over year|BLS|Measures prices received by domestic producers across commodities. Different from the headline final-demand PPI. A change need not pass through to shoppers.
2|unemp|Unemployment|UNRATE|M|level|%|1|Labor force share|BLS|The share of the labor force without a job and seeking work or on temporary layoff. Changes in participation also move this rate.
2|jobs|Nonfarm payrolls|PAYEMS|M|delta|K|0|Monthly change|BLS|Net jobs added or lost on nonfarm payrolls, in thousands. Counts jobs. Unemployment comes from a separate household survey of people.
2|jobs3|Average payroll change|PAYEMS|M|jobs3|K|1|3-month mean|BLS|Average number of jobs added each month across the past three months, in thousands. Revisions can shift the comparison.
2|claims|New jobless claims|ICSA|W|thousands|K|0|Weekly filings|U.S. Labor Department|New unemployment insurance applications. A sustained rise can signal more layoffs before the monthly jobs report.
2|claims4|Smoothed jobless claims|IC4WSA|W|thousands|K|1|4-week mean|U.S. Labor Department|Average weekly filings over four weeks. Smooths holidays and short-lived disruptions.
2|wages|Hourly pay growth|CES0500000003|M|yoy|%|2|Year over year|BLS|Average hourly earnings on private nonfarm payrolls. A shift in the mix of jobs can change the average.
2|openings|Job openings|JTSJOL|M|millions|M|2|Open positions|BLS|Vacancies on the last business day of the month. Job openings show demand for workers before a hire takes place.
2|labor|Labor momentum index|FRBKCLMCIM|M|level|idx|2|Index level|Kansas City Fed|A composite of changing labor conditions. A positive reading signals improving conditions relative to the index baseline.
3|target|Fed target range|DFEDTARL,DFEDTARU|D|range|%|2|Policy corridor|Federal Reserve|The target range for overnight federal funds trading. The line tracks the upper bound. Compare both ends with the rate banks actually paid.
3|eff|Effective fed funds|EFFR|D|level|%|2|Overnight|New York Fed|The effective overnight rate on actual federal funds trades. Banks and money markets respond faster to changes than many long-term borrowers.
3|t3|3-month Treasury|DGS3MO|D|level|%|2|Annual yield|Federal Reserve|A short-term benchmark for dollar cash. An annualized quotation does not equal three months of interest.
3|t2|2-year Treasury|DGS2|D|level|%|2|Annual yield|Federal Reserve|A short-maturity government yield sensitive to expectations about Fed policy and inflation.
3|t5|5-year Treasury|DGS5|D|level|%|2|Annual yield|Federal Reserve|A medium-term benchmark for financing and bond valuations.
3|t10|10-year Treasury|DGS10|D|level|%|2|Annual yield|Federal Reserve|A reference for longer borrowing and discount rates. Yields rise when prices of existing fixed-rate bonds fall, other things equal.
3|t30|30-year Treasury|DGS30|D|level|%|2|Annual yield|Federal Reserve|A long-term government borrowing rate. Long bonds are especially sensitive to changes in yields.
3|curve|10-year minus 2-year|DGS10,DGS2|D|spread|bp|0|Yield spread|Federal Reserve|The extra yield for lending to the government for ten years versus two. A negative gap means inversion. Shape alone cannot date a recession.
3|real|10-year real yield|DFII10|D|level|%|2|Inflation-linked|Federal Reserve|The yield on inflation-protected U.S. Treasury debt. Higher real yields increase the return investors can seek above inflation before taxes.
3|breakeven|10-year breakeven|T10YIE|D|level|%|2|Market pricing|St. Louis Fed|The gap between nominal and inflation-linked yields. Includes risk and liquidity premiums, so a pure inflation forecast would be too strong a reading.
3|m2|M2 money growth|M2SL|M|yoy|%|2|Year over year|Federal Reserve|Growth in currency and liquid deposits, including retail money funds. Faster money growth alone cannot predict inflation.
3|balance|Fed assets|WALCL|W|trillions|$T|3|Wednesday level|Federal Reserve|Total assets held by the Federal Reserve. A balance sheet shift can reflect lending, maturities or asset purchases.
4|income|Real disposable income|DSPIC96|M|yoy|%|2|Year over year|BEA|Household income after taxes and inflation. Compare with real spending to judge whether purchases are keeping pace with income.
4|saving|Personal saving rate|PSAVERT|M|level|%|1|Income share|BEA|Share of disposable personal income saved. A decline may reflect stronger spending, strained budgets or both.
4|realpay|Real hourly pay|CES0500000003,CPIAUCSL|M|realpay|%|2|Year over year|BLS|Average private hourly pay divided by seasonally adjusted CPI. A negative change means the average hour buys less of that basket than a year ago.
4|retail|Retail sales|RSAFS|M|yoy|%|2|Nominal, yearly|Census Bureau|Sales at retailers and food services in current dollars. A gain may reflect higher prices, greater volume or both.
4|service|Debt service burden|TDSP|Q|level|%|2|Income share|Federal Reserve|Scheduled household debt payments as a share of disposable income. Higher payments can leave less room for new spending.
4|cards|Credit card delinquencies|DRCCLACBS|Q|level|%|2|Bank loans|Federal Reserve|Share of commercial bank credit card loan balances delinquent. Higher readings signal more payment difficulty.
4|arrears|Mortgage delinquencies|DRSFRMACBS|Q|level|%|2|Bank loans|Federal Reserve|Delinquent share of single-family residential mortgages at domestic offices of commercial banks. Coverage excludes some lenders.
5|orders|Factory orders|AMTMNO|M|yoy|%|2|Nominal, yearly|Census Bureau|New U.S. manufacturing orders in current dollars. Large contracts and higher prices can lift orders without a comparable rise in output.
5|profits|After-tax corporate profits|CP|Q|yoy|%|2|Nominal, yearly|BEA|Aggregate corporate profits after tax, without inventory valuation or capital consumption adjustments. This series covers more than listed stocks.
5|starts|Housing starts|HOUST|M|millions|M|3|Annualized units|Census Bureau & HUD|New housing units started at a seasonally adjusted annual pace. Financing costs, weather and land supply all matter.
5|mortgage|30-year mortgage|MORTGAGE30US|W|level|%|2|Fixed rate|Freddie Mac|Average U.S. 30-year fixed mortgage rate in the Primary Mortgage Market Survey. Individual quotes depend on the loan and borrower.
5|lending|Bank lending standards|DRTSCILM|Q|level|%|1|Net tightening|Federal Reserve|Net share of banks tightening commercial and industrial loan standards for large and middle-market firms. Positive means more banks tightened than eased.
6|nfci|Financial conditions|NFCI|W|level|idx|2|Standard deviations|Chicago Fed|Positive means tighter financial conditions than the historical average. Negative means looser. Direction and level answer different questions.
6|stress|Financial stress|STLFSI4|W|level|idx|2|Index level|St. Louis Fed|Weekly index based on rates and market spreads. Above zero indicates above-average stress on the index scale.
6|vix|VIX|VIXCLS|D|level|idx|2|Index points|Cboe|S&P 500 options imply an annualized volatility for the coming 30 days. A higher reading says more about expected movement than direction.
6|credit|Short-term funding spread|DCPF3M,DTB3|D|spread|bp|0|90 days vs 3 months|Federal Reserve|AA financial commercial paper rate less the three-month Treasury bill discount rate on the same date. A short funding proxy. Quote conventions and liquidity can affect the gap.
7|debt|Federal debt / GDP|GFDEGDQ188S|Q|level|%|1|Gross debt|St. Louis Fed|Total federal debt relative to annualized nominal output. Debt includes intragovernmental holdings. Debt service also depends on maturity and rates.
7|budget|Federal fiscal balance|FYFSGDA188S|A|level|%|2|Share of GDP|OMB & St. Louis Fed|Annual surplus or deficit relative to GDP. Negative means the federal government spent more than revenue. This annual measure lags current events.
7|trade|Trade balance|BOPGSTB|M|billions|$B|1|Goods & services|BEA & Census Bureau|Exports less imports in billions of dollars. A negative reading means imports exceeded exports. Domestic demand can widen a deficit.
7|usd|Broad U.S. dollar|DTWEXBGS|D|level|idx|2|Trade-weighted|Federal Reserve|Nominal dollar index against trading partners. A stronger dollar can reduce import costs and challenge exporters.
7|oil|WTI crude oil|DCOILWTICO|D|level|$|2|Per barrel|U.S. EIA|Cushing spot crude oil price. Oil affects transport costs, fuel prices and headline inflation.
7|copper|Global copper|PCOPPUSDM|M|level|$|0|Per metric ton|IMF|Monthly average copper price in U.S. dollars. Production interruptions and exchange rates can move the price alongside industrial demand."""
SCHEMA = [dict(zip(('group','id','name','sid','freq','op','unit','dp','basis','agency','meaning'),line.split('|'))) for line in CATALOG.splitlines()]
IDS = sorted({s for x in SCHEMA for s in x['sid'].split(',')})

# Public data adapters
def fetch(url,params=None,body=None,timeout=10):
    if params:
        url += '?' + urlparse.urlencode(params)
    headers={'User-Agent':'EconomicIntelligence/1.0 (economic research)','Accept-Encoding':'identity'}
    if body is not None:
        headers['Content-Type']='application/json'
        body=json.dumps(body).encode()
    with urlrequest.urlopen(urlrequest.Request(url, data=body, headers=headers),timeout=timeout) as r:
        return r.read(16000000).decode('utf-8-sig')

def numeric(pairs,start,stop):
    out={}
    for s,v in pairs:
        try:
            d=date.fromisoformat(str(s)[:10])
            x=float(v)
            if math.isfinite(x) and start<=d<=stop:
                out[d.isoformat()]=x
        except (TypeError,ValueError,OverflowError):
            continue
    return dict(sorted(out.items()))

def fred_series(sid,day,key,compact=False):
    begin=day-timedelta(days=3653 if sid not in ['FYFSGDA188S'] else 10958)
    if key:
        try:
            txt=fetch('https://api.stlouisfed.org/fred/series/observations',
                      dict(series_id=sid,api_key=key,file_type='json',observation_start=begin,observation_end=day))
            obs=numeric(((o['date'],o['value']) for o in json.loads(txt)['observations']),begin,day)
            if obs: return obs,'FRED API'
        except Exception: pass
    # This public CSV endpoint can be unavailable or delayed. Never log the authenticated URL.
    try:
        text=fetch('https://fred.stlouisfed.org/graph/fredgraph.csv',dict(id=sid) if compact else dict(id=sid,cosd=begin,coed=day))
        rows=csv.reader(io.StringIO(text))
        header=next(rows)
        col=header.index(sid)
        obs=numeric(((r[0],r[col]) for r in rows if len(r)>col),begin,day)
        if obs: return obs,'FRED CSV'
    except Exception: pass
    return {},'Unavailable'

def treasury_data(day):
    # Daily par yields, current calendar year and the prior month around New Year.
    result={s:{} for s in TENO}
    for yr in sorted({day.year,(day-timedelta(days=35)).year}):
        try:
            txt=fetch('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml',
                      {'data':'daily_treasury_yield_curve','field_tdr_date_value':yr})
            for elem in ET.fromstring(txt).iter():
                if elem.tag.split('}')[-1]!='properties': continue
                x={n.tag.split('}')[-1]:n.text for n in elem}
                d=x.get('NEW_DATE','')[:10]
                for s,f in TENO.items():
                    if x.get(f):
                        result[s].update(numeric([(d,x[f])],date(yr,1,1),day))
        except Exception: pass
    return result

BLS_CODES={'CPIAUCNS':'CUUR0000SA0','CPIAUCSL':'CUSR0000SA0','CPILFESL':'CUSR0000SA0L1E',
           'UNRATE':'LNS14000000','PAYEMS':'CES0000000001','CES0500000003':'CES0500000003'}
def bls_data(day):
    rev={v:k for k,v in BLS_CODES.items()}
    text=fetch('https://api.bls.gov/publicAPI/v2/timeseries/data/',
               body={'seriesid':list(rev),'startyear':str(day.year-8),'endyear':str(day.year)})
    result={}
    for item in json.loads(text)['Results']['series']:
        s=rev.get(item['seriesID'])
        pairs=[(x['year']+'-'+x['period'][1:]+'-01',x['value']) for x in item['data']
               if re.fullmatch(r'M(0[1-9]|1[0-2])',x['period'])]
        if s: result[s]=numeric(pairs,date(day.year-8,1,1),day)
    return result

def combine(raw,via,overlay,label):
    # Keep one source per series where possible. Extend Treasury history only with explicitly dated rows.
    for k,observations in overlay.items():
        if not observations: continue
        old=raw.get(k,{})
        if not old or max(observations)>max(old):
            raw[k]=dict(sorted({**old,**observations}.items())) if k in TENO else dict(sorted(observations.items()))
            via[k]=(via.get(k,'')+' + ' if old and k in TENO else '')+label

def pool_map(keys,func,workers=4):
    def invoke(k):
        try: return func(k)
        except Exception: return None
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip(keys,pool.map(invoke,keys)))


# Separate optional series keep the 55-indicator publication gate stable.
INDUSTRIES = {
    'USMINE':'Mining and logging', 'USCONS':'Construction', 'MANEMP':'Manufacturing',
    'USTPU':'Trade, transport and utilities', 'USINFO':'Information',
    'USFIRE':'Financial activities', 'USPBS':'Professional and business services',
    'USEHS':'Private education and health', 'USLAH':'Leisure and hospitality',
    'USSERV':'Other services', 'USGOVT':'Government'
}
EXTRAS = [*INDUSTRIES, 'SAHMREALTIME']

# A descriptive rubric, not an estimated model. Anchors run from 0 to 100 points.
FACTORS = [
    ('gdp','Output',-2,4,'Annualized real GDP growth. Expanding production can support sales.'),
    ('jobs3','Hiring',-100,200,'Monthly payroll gains averaged over three months. Hiring supports household income.'),
    ('spend','Demand',-2,4,'Real spending growth over one year. Higher volumes can help businesses cover fixed costs.'),
    ('pce','Price stability',4,0,'Absolute distance from 2% annual PCE inflation, in percentage points. Both extremes lower the score.'),
    ('nfci','Financing',1,-1,'Chicago Fed index. Lower values indicate easier access to funding relative to history.'),
    ('vix','Volatility',35,12,'Expected size of S&P 500 swings. Calmer markets score higher even when shares are expensive.')
]

def conditions(m):
    rows=[]
    for key,label,low,high,description in FACTORS:
        r=m[key]
        points=None
        if r['status']=='ok':
            x=r['value']
            if key=='pce': x=abs(x-2)
            points=round(max(0,min(100,100*(x-low)/(high-low))))
        rows.append(dict(key=key,label=label,score=points,low=low,high=high,why=description))
    total=round(stat.mean(r['score'] for r in rows)) if all(r['score'] is not None for r in rows) else None
    return dict(rows=rows,score=total)

def additional_data(raw,m,day):
    # Compare all industries to the same national payroll period. Never fill missing months.
    payroll=m['jobs']
    industries=[]
    if payroll['status']=='ok':
        end=date.fromisoformat(payroll['date'])
        for sid,label in INDUSTRIES.items():
            s=raw.get(sid,{})
            if s.get(end,0)<=0: continue
            rates={}
            for n in [1,3,12]:
                base=s.get(shift(end,-n))
                if base and base>0:
                    rates[str(n)]=dict(rate=100*(s[end]/base-1),jobs=s[end]-base)
            if rates:industries.append(dict(name=label,sid=sid,rates=rates))
    sahm=raw.get('SAHMREALTIME',{})
    d=max(sahm,default=None)
    current=bool(d and (day-cutoff(d,'M')).days<=78 and
                 (not m['unemp']['date'] or d.isoformat()>=m['unemp']['date']))
    return dict(industries=industries,conditions=conditions(m),
                recession=dict(current=current,period=period(d,'M'),value=sahm.get(d),
                               history=[[t.isoformat(),v] for t,v in sorted(sahm.items())]))


def pull(now):
    day=now.date()
    key=os.environ.get('FRED_API_KEY','').strip()
    def fetch_many(sid):
        time.sleep(1.55)
        for attempt in range(2):
            data,source=fred_series(sid,day,key,compact=bool(attempt))
            if data: return data,source
            if attempt==0:time.sleep(1.1)
        return {},'Unavailable'
    with ThreadPoolExecutor(max_workers=3) as aux:
        parallel=[aux.submit(fn,*args) for fn,args in [(treasury_data,(day,)),(bls_data,(day,)),(release_data,(day,key))]]
        core=['GDPC1','PCEPI','MORTGAGE30US','DFEDTARL','DFEDTARU']
        responses=pool_map(core,fetch_many,3)
        if any(v and v[0] for v in responses.values()):
            responses.update(pool_map([s for s in IDS if s not in core],fetch_many,3))
            responses.update(pool_map(EXTRAS,fetch_many,3))
        else:
            print("Core FRED sources unavailable. Stopping further requests to this provider.",flush=True)
            responses.update({s:None for s in IDS if s not in responses})
        raw={k:(v or ({},''))[0] for k,v in responses.items()}
        via={k:(v or ({},'Unavailable'))[1] for k,v in responses.items()}
        side=[]
        for job,default in zip(parallel,[{},{},[]]):
            try:side.append(job.result())
            except Exception:side.append(default)
    combine(raw,via,side[0],'U.S. Treasury')
    combine(raw,via,side[1],'BLS API')
    return dict(raw=raw,via=via,events=side[2],fetched=now.isoformat(),archived=False)

# Release schedules
BLSCAL='https://www.bls.gov/schedule/'
BEACAL='https://www.bea.gov/news/schedule'
FEDCAL='https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'
MONTHLY='https://www.federalreserve.gov/newsevents/calendar.htm'
FCAL='https://fred.stlouisfed.org/releases/calendar'
EV={
'minutes':('Fed meeting minutes','Look for differences over inflation risk and how much evidence officials want before changing rates.',MONTHLY),
'fed':('Fed policy meeting ends','Compare the target range and statement with the previous decision. Check guidance on employment and prices.',FEDCAL),
'jobs':('Employment report','Compare payrolls, revisions and unemployment. One soft month carries less weight than several in a row.',BLSCAL),
'cpi':('Consumer prices','Check whether the monthly core reading confirms the direction of annual inflation.',BLSCAL),
'ppi':('Producer prices','Look for broad cost changes that may reach consumer prices or business margins.',BLSCAL),
'jolts':('Job openings','Check hiring and quits alongside vacancies to gauge bargaining power.',BLSCAL),
'gdp':('Gross domestic product','Check spending and investment contributions. A revision can change the previous growth story.',BEACAL),
'pce':('Income, spending & PCE','Compare core inflation with overall inflation, then test whether real spending is outpacing real income.',BEACAL),
'trade':('International trade','Separate changes in imports from movements in exports before judging the impact on GDP.',BEACAL),
'industrial':('Industrial production','Check factory output separately from mining and utilities to test the manufacturing trend.',MONTHLY),
'retail':('Retail sales','Compare nominal growth with price changes before inferring a pickup in buying volume.',FCAL),
'starts':('Residential construction','Look for agreement between building permits and starts. High borrowing costs can affect both.',FCAL),
'claims':('Jobless claims','Use the four-week average to look past holiday swings in layoffs.',FCAL)}
def event_type(name):
    for phrase,k in [('Personal Income and Outlays','pce'),('Gross Domestic Product','gdp'),
       ('GDP (','gdp'),('U.S. International Trade in Goods and Services','trade'),
       ('Consumer Price Index','cpi'),('Producer Price Index','ppi'),('Employment Situation','jobs'),
       ('Job Openings and Labor Turnover','jolts'),('Industrial Production and Capacity','industrial'),
       ('Advance Monthly Sales for Retail','retail'),('New Residential Construction','starts'),
       ('Unemployment Insurance Weekly','claims')]:
        if name.lower().lstrip().removeprefix('the ').startswith(phrase.lower()):return k

def fed_meetings(html,years):
    clean=unescape(re.sub(r'<[^>]+>', ' ',html))
    clean=' '.join(clean.split())
    items=[]
    for yr in years:
        h=re.search(str(yr)+r'\s+FOMC Meetings(.+?)(?:\d{4}\s+FOMC Meetings|\bNote\s*:|Back to Top|$)', clean, flags=re.I)
        if not h:continue
        for match in re.finditer(r'\b('+'|'.join(calendar.month_name[1:])+r')\s+(\d{1,2})\s*[-–]\s*(\d{1,2})\b',h.group(1)):
            if int(match[3])!=int(match[2])+1: continue
            try: items.append([date(yr,list(calendar.month_name).index(match[1]),int(match[3])).isoformat(),'fed','',FEDCAL])
            except ValueError: pass
    return items

def month_schedule(month):
    # Check official monthly lists for releases that are absent from a feed.
    # Times on the agency sites are Eastern. Do not invent a release time.
    items=[]
    bls=f'https://www.bls.gov/schedule/{month.year}/{month.month:02d}_sched_list.htm'
    def strip_html(doc):
        return ' '.join(unescape(re.sub(r'<[^>]+>',' ',doc)).split())
    try:
        text=strip_html(fetch(bls,timeout=6))
        for m in re.finditer(r'([A-Za-z]+ \d{1,2}, \d{4}) (\d{1,2}:\d{2} [AP]M) ',text):
            k=event_type(text[m.end():m.end()+100])
            if k not in ('jolts','jobs','cpi','ppi'):continue
            when=datetime.strptime(m[1]+' '+m[2],'%B %d, %Y %I:%M %p')
            if (when.year,when.month)==(month.year,month.month):
                items.append([when.date().isoformat(),k,when.strftime('%H:%M'),bls])
    except Exception:pass
    url='https://www.federalreserve.gov/newsevents/'+month.strftime('%Y-%B').lower()+'.htm'
    try:
        text=strip_html(fetch(url,timeout=6))
        clock=r'(\d{1,2}:\d\d) ([ap])\.m\. '
        for kind,pattern in [
            ('industrial',r'G\.17 [-–] Industrial Production and Capacity Utilization (\d{1,2})\b'),
            ('minutes',r'FOMC Minutes Meeting of [A-Za-z]+ \d{1,2}[-–]\d{1,2} (\d{1,2})\b')]:
            for m in re.finditer(clock+pattern,text,re.I):
                tm=datetime.strptime(m[1]+' '+m[2].upper()+'M','%I:%M %p').strftime('%H:%M')
                items.append([month.replace(day=int(m[3])).isoformat(),kind,tm,url])
    except Exception:pass
    return items

# The last published BLS schedule is a fallback for outages. Prefer live
# listings, suppress old dates when an agency changes its calendar and mark
# the source date explicitly. Do not project dates past the supplied year.
BLS_SCHEDULE={
    'jobs':('empsit','08:30','0108 0205 0305 0402 0507 0604 0702 0806 0903 1008 1105 1203'),
    'cpi':('cpi','08:30','0113 0211 0310 0413 0512 0610 0714 0811 0914 1014 1110 1210'),
    'ppi':('ppi','08:30','0114 0212 0312 0414 0513 0611 0715 0810 0910 1015 1112 1215'),
    'jolts':('jolts','10:00','0105 0202 0309 0330 0504 0602 0629 0803 0831 1005 1102 1201')
}
def add_bls_dates(items,day,end):
    for k,(slug,clock,dates) in BLS_SCHEDULE.items():
        link=BLSCAL+'news_release/'+slug+'.htm'
        direct=[]
        try:
            doc=fetch(link,timeout=5)
            plain=' '.join(unescape(re.sub(r'<[^>]+>',' ',doc)).split())
            for m in re.finditer(r'([A-Za-z]{3})\.? (\d{1,2}), (\d{4}) (\d{1,2}:\d{2} [AP]M)',plain):
                try:at=datetime.strptime(' '.join(m.groups()),'%b %d %Y %I:%M %p')
                except ValueError:continue
                direct.append([at.date().isoformat(),k,at.strftime('%H:%M'),link])
        except Exception:pass
        if direct:
            covered={x[0][:7] for x in direct}
            items[:]=[x for x in items if x[1]!=k or x[0][:7] not in covered]
            items.extend(direct)
        known={x[0][:7] for x in items if x[1]==k}
        for mmdd in dates.split():
            d='2027-'+mmdd[:2]+'-'+mmdd[2:]
            if day.isoformat()<=d<=end.isoformat() and d[:7] not in known:
                items.append([d,k,clock,link,'BLS schedule checked Dec 30, 2026. Confirm any changes with BLS.'])

def release_data(day,key):
    end=day+timedelta(days=62)
    items=[]
    if key:
        try:
            params=dict(api_key=key,file_type='json',realtime_start=day,realtime_end=end,
                        include_release_dates_with_no_data='true',limit=1000,order_by='release_date',sort_order='asc')
            # Read earlier releases first and follow additional pages if necessary.
            for offset in range(0,6000,1000):
                page=json.loads(fetch('https://api.stlouisfed.org/fred/releases/dates',dict(params,offset=offset)))
                rows=page['release_dates']
                for rec in rows:
                    k=event_type(rec.get('release_name',''))
                    if k:items.append([rec['date'],k,'',FCAL])
                if not rows or offset+len(rows)>=int(page.get('count',0)):break
        except Exception: pass
    try:
        txt=fetch('https://www.bls.gov/schedule/news_release/bls.ics')
        for block in re.split('BEGIN:VEVENT',re.sub(r'\r?\n[ \t]','',txt))[1:]:
            start=re.search(r'DTSTART[^:\r\n]*:(\d{8})(?:T(\d{6})(Z)?)?',block)
            name=re.search(r'SUMMARY[^:\r\n]*:([^\r\n]+)',block)
            k=event_type(name[1]) if name else ''
            if not k or not start: continue
            at=datetime.strptime(start[1]+(start[2] or '000000'),'%Y%m%d%H%M%S')
            if start[3]: at=at.replace(tzinfo=timezone.utc).astimezone(EAST)
            items.append([at.date().isoformat(),k,at.strftime('%H:%M') if start[2] else '',BLSCAL])
    except Exception: pass
    month=day.replace(day=1)
    while month<=end:
        items.extend(month_schedule(month))
        month=shift(month,1)
    try: items.extend(fed_meetings(fetch(FEDCAL),{day.year,end.year}))
    except Exception: pass
    for link in [BEACAL, BEACAL+'/next-year']:
        try:
            page=fetch(link)
            plain=' '.join(unescape(re.sub(r'<[^>]+>',' ',page)).split())
            y=re.search(r'\bYear\s+(\d{4})\b',plain)
            if not y:continue
            for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',page,re.I|re.S):
                row=' '.join(unescape(re.sub(r'<[^>]+>',' ',tr)).split())
                d=re.search(r'('+'|'.join(calendar.month_name[1:])+r')\s+(\d{1,2})\s+(\d+:\d+ [AP]M)',row)
                ev=re.search(r'(GDP \(|Personal Income and Outlays|U.S. International Trade in Goods and Services)',row)
                if d and ev:
                    when=datetime.strptime(d[0]+' '+y[1],'%B %d %I:%M %p %Y')
                    items.append([when.date().isoformat(),event_type(ev[0]),when.strftime('%H:%M'),link])
        except Exception: pass
    add_bls_dates(items,day,end)
    return [x for x in items if x[1] and day.isoformat()<=x[0]<=end.isoformat()]

def event_list(events,now):
    result={}
    for d,k,tm,src,*note in events:
        if k not in EV or d<now.date().isoformat() or (d==now.date().isoformat() and tm and tm<now.strftime('%H:%M')):continue
        if not src.startswith(('https://www.federalreserve.gov/','https://www.bls.gov/','https://www.bea.gov/','https://fred.stlouisfed.org/')): continue
        if (d,k) in result and result[d,k]['time'] and not tm:continue
        label,meaning,_=EV[k]
        if note:meaning+=' '+note[0]
        result[d,k]=dict(date=d,time=tm,name=label,why=meaning,url=src,kind=k)
    return [result[k] for k in sorted(result,key=lambda x:(x[0],result[x]['time'] or '23:59',x[1]))]

# Calculations
def shift(d,n):
    y,m=divmod(d.year*12+d.month-1+n,12)
    return date(y,m+1,1)

def cutoff(d,f):
    if f=='A':return date(d.year,12,31)
    if f in ['M','Q']: return shift(d,3 if f=='Q' else 1)-timedelta(days=1)
    return d

def period(d,f):
    if not d: return 'Unavailable'
    d=date.fromisoformat(d) if isinstance(d,str) else d
    if f=='A':return str(d.year)
    if f=='Q':return 'Q'+str((d.month-1)//3+1)+' '+str(d.year)
    return d.strftime('%b %Y' if f=='M' else '%b %d, %Y').replace(' 0',' ')

def before(s,d,f,long=False):
    if not d:return None
    if f in ['M','Q','A']:
        return shift(d,-({'M':3 if long else 1,'Q':3,'A':12}[f]))
    if f=='W':
        aim=d-timedelta(days=28 if long else 7)
        return next((c for c in (aim,aim-timedelta(days=1),aim+timedelta(days=1)) if c in s),None)
    keys=sorted(v for v in s if v<d)
    need=20 if long else 1
    return keys[-need] if len(keys)>=need else None

def transform(row,raw):
    f,op=row['freq'],row['op']
    ids=row['sid'].split(',')
    a=raw.get(ids[0],{})
    b=raw.get(ids[-1],{})
    s={}
    for d in sorted(a.keys() & b.keys()):
        v,w=a[d],b[d]
        if op in ('qann','yoy','mom','mann','delta','jobs3','realpay'):
            n={'qann':3,'yoy':12,'mom':1,'mann':3,'delta':1,'jobs3':3,'realpay':12}[op]
            base=shift(d,-n)
            z=a.get(base)
            if z is None: continue
            if op in ('delta','jobs3'):v=(v-z)/n
            elif op=='realpay':
                if base not in b or min(w,z,b[base])<=0: continue
                v=(v*b[base]/(w*z)-1)*100
            elif z>0:
                v=((v/z)**(4 if op in ['qann','mann'] else 1)-1)*100
            else: continue
        elif op=='range':
            if w<v:continue
            v=w
        elif op=='spread':v=(v-w)*100
        elif op in ['thousands','millions','trillions','billions']:
            v/=1000000 if op=='trillions' else 1000
        if math.isfinite(v):s[d]=v
    return s

def calc_metric(r,raw,via,asof):
    f=r['freq']
    s=transform(r,raw)
    ids=r['sid'].split(',')
    d=max(s,default=None)
    last_source=min((max(raw.get(i,{}),default=date.min) for i in ids))
    lag=(asof-cutoff(d,f)).days if d else None
    limit={'D':10,'W':22,'M':78,'Q':145,'A':550}[f]
    state='missing' if d is None else 'late' if lag>limit or last_source>d else 'ok'
    prev=before(s,d,f)
    ref=before(s,d,f,True)
    v=s.get(d)
    lower=raw.get(ids[0],{}).get(d) if r['op']=='range' else None
    def delta(other):return round(v-s[other],8) if d and other in s else None
    h5=[(t,x) for t,x in s.items() if shift(d,-60)<=t<d] if d else []
    history=h5 if f!='A' else [(t,x) for t,x in s.items() if shift(d,-240)<=t<d]
    vals=[x for t,x in history]
    pct=z=None
    if len(vals)>={'A':15,'Q':18,'M':54,'W':234,'D':1100}[f]:
        mean=stat.mean(vals)
        sd=stat.stdev(vals)
        pct=round(100*(sum(x<v for x in vals)+0.5*sum(x==v for x in vals))/len(vals),1)
        z=round((v-mean)/sd,2) if sd>1e-10 else None
    # Thin long daily histories for display only. Calculations use the original cadence.
    if d:
        if f=='D':
            older={t.toordinal()//7:(t,x) for t,x in history if (d-t).days>120}
            history=list(older.values())+[(t,x) for t,x in history if (d-t).days<=120]
        history=history+[(d,v)]
    points=[[t.isoformat(),round(x,6)] for t,x in history]
    label={'D':'20 readings','W':'4 weeks','M':'3 months','Q':'1 quarter','A':'1 year'}[f]
    notes=[]
    if state=='missing':notes.append('No usable observation or comparison base. Excluded from the overview.')
    if d and last_source>d:notes.append('A newer input lacks a valid comparison base. The last computable result appears for reference.')
    if lag is not None and lag>limit:notes.append('Older than the freshness threshold. Excluded from the summary.')
    if d and prev not in s and f in ['Q','M','A']:
        notes.append('No change shown for '+period(prev,f)+'. The '+(period(shift(prev,-12),f)+' comparison base is missing.' if r['op'] in ('yoy','realpay') and any(shift(prev,-12) not in raw.get(k,{}) for k in ids) else 'calculation lacks a required observation.'))
    if d and f in ['M','Q'] and any((b.year-a.year)*12+b.month-a.month>(1 if f=='M' else 3) for (a,_),(b,_) in zip(history,history[1:])):
        notes.append('The chart leaves a gap where a level or comparison base is missing.')
    return {**r,'group':int(r['group']),'dp':int(r['dp']),'series':points,'value':v,'lo':lower,
            'date':d.isoformat() if d else None,'period':period(d,f),'change':delta(prev),'move':delta(ref),
            'prior':s.get(prev),'priorDate':period(prev,f) if prev in s else '', 'base':s.get(ref),
            'baseDate':period(ref,f) if ref in s else '', 'horizon':label,'pct':pct,'z':z,'n':len(vals),
            'status':state,'notes':notes,'sources':list(dict.fromkeys(via.get(k,'Unavailable') for k in ids))},s

def markets():
    # URLs and widget symbol identifiers only. No private price feed is deployed.
    nasdaq={'IBIT','QQQ','IEF','TLT'}
    stocks=[]
    for t,n in FUNDS.items():
        exchange='NASDAQ' if t in nasdaq else 'AMEX'
        stocks.append(dict(ticker=t,name=n,sector=t in SECTORS,symbol=exchange+':'+t,
                           url=f'https://www.tradingview.com/symbols/{exchange}-{t}/'))
    return dict(rows=stocks,source='TradingView')

def matched(histories,metrics,ids,months=0):
    if any(metrics[k]['status']!='ok' for k in ids):return None
    ix=set.intersection(*(set(histories[k]) for k in ids))
    if not ix: return None
    d=max(ix)
    if any((max(histories[k])-d).days>40 for k in ids):return None
    if months and shift(d,-months) not in ix:return None
    return d, [histories[k][d]-(histories[k][shift(d,-months)] if months else 0) for k in ids]

def yield_curve(h,m):
    ids=['t3','t2','t5','t10','t30']
    if any(m[k]['status']!='ok' for k in ids):return {}
    days=sorted(set.intersection(*(set(h[k]) for k in ids)))
    if not days or (max(h['t10'])-days[-1]).days>7:return {}
    def row(d):return dict(period=period(d,'D'),values=[h[k][d] for k in ids])
    return {'latest':row(days[-1]),'prior':row(days[-21]) if len(days)>20 else None,'ids':ids}

def build(data):
    when=datetime.fromisoformat(data['fetched']).astimezone(EAST)
    today=when.date()
    raw={k:{date.fromisoformat(d):v for d,v in data['raw'].get(k,{}).items()
            if d<=today.isoformat() and isinstance(v,(float,int)) and math.isfinite(v)} for k in IDS+EXTRAS}
    m,h={},{}
    for r in SCHEMA:
        m[r['id']],h[r['id']]=calc_metric(r,raw,data['via'],today)
    funds=markets()
    return {**additional_data(raw,m,today),'metrics':m,'markets':funds,'groups':GROUPS,'curve':yield_curve(h,m),
            'events':event_list(data['events'],when),'asof':today.isoformat(),
            'stamp':when.strftime('%b %d, %Y · %I:%M %p ET').replace(' 0',' '),
            'read':interpret(h,m),'good':sum(r['status']=='ok' for r in m.values()),
            'archived':data['archived'],'updatedAt':when.isoformat(),'seriesCount':len(IDS),
            'calendarLinks':{'BLS':BLSCAL,'BEA':BEACAL,'Fed':MONTHLY,'FOMC':FEDCAL,'FRED':FCAL}}

# Economic relationships
def interpret(h,m):
    def val(k,field='value'):
        return m[k][field] if m[k]['status']=='ok' else None
    def good(*keys):return all(val(k)!=None for k in keys)
    def per(k):return m[k]['period']
    def move(x,digits=2):
        return ('up ' if x>0 else 'down ' if x<0 else 'unchanged')+(f'{abs(x):.{digits}f}' if x else '')
    def signed(x,dp=2):return f'{x:+.{dp}f}'.replace('-','−')
    def jobtext(n):
        count=f'{abs(n)*1000:,.0f}'
        return ('rose by '+count if n>0 else 'fell by '+count if n<0 else 'were flat')
    def add(group,title,body,keys):
        details.append(dict(group=group,title=title,body=body,keys=keys))
    details=[]
    growth,emp,pce,income=map(val,('gdp','jobs','pce','income'))
    lead=''
    if growth is not None:
        acceleration=val('gdp','change')
        lead=('Growth picked up' if acceleration is not None and acceleration>0.05 else
              'Growth slowed' if acceleration is not None and acceleration<-.05 else 'Output grew') if growth>0 else ('Output shrank' if growth<0 else 'Output was flat')
        if emp is not None:
            lead+=(' as payrolls rose' if growth>0 else ' while payrolls rose') if emp>0 else (', but payrolls slipped' if growth>0 else ' and payrolls fell') if emp<0 else ' while payrolls held flat'
    else:lead='A partial view of the U.S. economy'
    lines=[]
    if growth is not None:
        lines.append(f'Real GDP {"grew" if growth>=0 else "fell"} at a {abs(growth):.1f}% annual pace in {per("gdp")}.')
    if emp is not None:
        lines.append(f'Payrolls {jobtext(emp)} in {per("jobs")}.')
    if pce is not None:
        lines.append(f'PCE inflation was {pce:.2f}% in {per("pce")}, '+('above' if pce>2.005 else 'below' if pce<1.995 else 'at')+' the Fed’s 2% longer-run goal.')
    if not lines:lines=['Key releases could not be retrieved. Check the data coverage before drawing conclusions.']
    if good('gdp','gdp_y'):
        y=val('gdp_y')
        body=f'Output changed {signed(growth,1)}% at an annual rate in {per("gdp")}, versus {signed(y)}% over the past year. '
        body+=('The latest quarter ran faster than the full year. A repeat would require continued demand.' if growth>y else
               'The latest quarter ran more slowly than the annual pace. Watch new consumption and investment readings.' if growth<y else 'The two periods show similar growth rates.')
        add(0,'Quarterly pace versus yearly growth',body,['gdp','gdp_y'])
    if good('industrial','industry_m'):
        a,b=val('industrial'),val('industry_m')
        add(0,'What factories, mines and utilities show',
            f'Industrial output changed {signed(b)}% in {per("industry_m")} and {signed(a)}% over a year. '+
            ('The latest month moved against the longer trend. Check the next release before calling a turn.' if a*b<0 else 'Production covers a narrower slice of the economy than GDP.'),['industry_m','industrial'])
    pair=matched(h,m,['industrial','core'],3)
    if pair:
        d,(a,b)=pair
        label=('Industrial growth '+('accelerated' if a>0 else 'slowed')+' as core inflation '+('rose' if b>0 else 'fell')) if abs(a)>.05 and abs(b)>.05 else 'No clear shift in both measures'
        add(0,label,f'From {period(shift(d,-3),"M")} to {period(d,"M")}, annual industrial growth changed {signed(a)} percentage points and core PCE inflation changed {signed(b)} points. '+
            ('Stronger industrial demand could help producers, while firmer inflation can keep financing expensive.' if min(a,b)>.05 else 'A three-month comparison describes momentum. Services and supply shocks can tell a different story.'),['industrial','core'])
    if good('pce','core','core3') and len({m[k]['date'] for k in ('pce','core','core3')})==1:
        a,b=val('core3'),val('core')
        phr='faster than' if a>b+.05 else 'slower than' if a<b-.05 else 'close to'
        add(1,'Is inflation easing?',f'Core PCE ran at {a:.2f}% annualized over the latest three months, {phr} the {b:.2f}% 12-month rate. Food and energy help explain the gap between core and overall inflation. Short periods can be volatile.',['pce','core','core3'])
    if good('cpi','cpi_m') and m['cpi']['date']==m['cpi_m']['date']:
        a,b=val('cpi'),val('cpi_m')
        add(1,'Monthly and annual prices',f'CPI changed {signed(b)}% in {per("cpi_m")} after seasonal adjustment. Prices were {abs(a):.1f}% '+('higher' if a>=0 else 'lower')+' than one year earlier before seasonal adjustment. A monthly change and a yearly change can point in opposite directions.',['cpi','cpi_m'])
    if good('jobs','unemp','jobs3') and m['jobs']['date']==m['unemp']['date']:
        u=val('unemp')
        a=val('jobs3')
        add(2,'Why two jobs numbers can disagree',f'Payrolls {jobtext(emp)} in {per("jobs")}. The three-month average was {signed(a,1)} thousand jobs a month. Unemployment was {u:.1f}%. Employers count jobs, while a household survey counts people and tracks labor force participation.',['jobs','unemp','jobs3'])
    if good('claims4','openings'):
        a=val('claims4','move')
        if a is not None:
            add(2,'Layoffs versus vacancies',f'The four-week average of new claims changed by {signed(a,1)} thousand from four weeks earlier. Employers reported {val("openings"):.2f} million openings for {per("openings")}. A vacancy is a hiring plan, and a claim is a filing after a job loss.',['claims4','openings'])
    if good('target','eff','t10'):
        a,b,c=val('target','lo'),val('target'),val('eff')
        add(3,'The Fed and the cost of money',f'The policy range is {a:.2f}–{b:.2f}%. The effective overnight rate was {c:.2f}% on {per("eff")}. The 10-year yield was {val("t10"):.2f}% on {per("t10")}. Longer rates also reflect expected inflation, growth and compensation for lending over time.',['target','eff','t10'])
    if good('curve','t2','t10'):
        slope=val('curve')
        delta=val('curve','move')
        change=f'The spread changed {signed(delta,0)} basis points over 20 matched readings. ' if delta is not None else ''
        add(3,'What the yield curve says',f'On {per("curve")}, the 10-year yield was {abs(slope):.0f} basis points '+('above' if slope>=0 else 'below')+' the 2-year yield. '+change+'The slope alone cannot date a recession.',['curve','t10','t2'])
    if good('m2','balance'):
        add(3,'Money supply and central bank assets',f'M2 changed {signed(val("m2"))}% over a year. Fed assets totaled \u0024{val("balance"):.2f} trillion on {per("balance")}. M2 measures liquid balances held by the public. Fed assets reflect central bank operations. Neither directly measures demand for loans.',['m2','balance'])
    pair=matched(h,m,['spend','income'])
    if pair:
        d,(s,i)=pair
        text=('Spending outpaced income' if s>i else 'Income outpaced spending' if s<i else 'Income and spending grew together')
        body=f'In {period(d,"M")}, real spending changed {signed(s)}% over a year and real disposable income changed {signed(i)}%. '
        body+=('A persistent gap may require lower saving or more borrowing.' if s>i else 'Income growth relative to spending can leave room to build savings.')
        add(4,text,body,['spend','income','saving'])
    if good('realpay','wages') and m['wages']['date']==m['realpay']['date']:
        a=val('realpay')
        add(4,'What an hour of work buys',f'Average hourly earnings changed {signed(val("wages"))}% in dollars over one year. After adjusting for prices, buying power per hour changed {signed(a)}%. Hours worked, benefits and taxes also shape household budgets.',['realpay','wages','cpi'])
    if good('service','cards'):
        add(4,'Household debt pressure',f'Scheduled debt payments absorbed {val("service"):.2f}% of disposable income in {per("service")}. Credit card delinquencies at banks measured {val("cards"):.2f}% in {per("cards")}. A rising burden alongside more late payments would warrant attention.',['service','cards','arrears'])
    if good('mortgage','starts'):
        add(5,'The cost of financing a home',f'The average 30-year mortgage was {val("mortgage"):.2f}% on {per("mortgage")}. Housing starts ran at {val("starts"):.3f} million units annualized in {per("starts")}. Higher rates can weaken affordability even as builders respond to scarce supply.',['mortgage','starts'])
    if good('orders','industrial'):
        add(5,'Orders versus production',f'Orders changed {signed(val("orders"))}% in current dollars over a year to {per("orders")}. Real industrial production changed {signed(val("industrial"))}% through {per("industrial")}. Price changes and delivery delays can drive a gap.',['orders','industrial','ppi'])
    if good('stress','nfci'):
        f,v=val('nfci'),val('stress')
        add(6,'Are financial conditions unusually tight?',f'The Chicago Fed index was {f:+.2f}, indicating '+('tighter' if f>=0 else 'looser')+f' conditions than average. At {v:+.2f}, St. Louis Fed stress was '+('above' if v>=0 else 'below')+' its historical average. These broad measures can miss difficulty for individual borrowers.',['nfci','stress','lending'])
    if good('credit','vix'):
        add(6,'Funding and stock market uncertainty',f'The short-term funding spread measured {val("credit"):.0f} basis points on {per("credit")}. VIX was {val("vix"):.2f} on {per("vix")}. Widening funding spreads alongside rising expected volatility would point to strain across two markets.',['credit','vix'])
    if good('debt','budget'):
        add(7,'Debt and deficit measure different things',f'Gross federal debt was {val("debt"):.1f}% of GDP in {per("debt")}. The budget balance for {per("budget")} was {signed(val("budget"))}% of GDP. Debt is an accumulated amount. The balance measures one year of revenue less spending.',['debt','budget'])
    if good('usd','trade'):
        add(7,'The dollar and trade',f'The broad dollar index was {val("usd"):.2f} on {per("usd")}. The goods and services balance was {signed(val("trade"),1)} billion dollars in {per("trade")}. Currency effects can reach import prices before they change trade volumes.',['usd','trade'])
    cross=[]
    if good('pce','core') and m['pce']['date']==m['core']['date']:
        d=val('pce','change')
        c=val('core','change')
        if None not in (d,c):
            tone=('Overall inflation cooled while core inflation rose.' if d<0<c else 'Core inflation cooled while overall inflation rose.' if c<0<d else 'The broad and core measures both eased.' if max(d,c)<0 else 'Both price measures accelerated.' if min(d,c)>0 else 'At least one price measure held steady.')
            cross.append(['Prices',tone,f'Annual PCE inflation moved {signed(d)} percentage points in one month. The core rate moved {signed(c)} points.','core'])
    if good('spend','income') and matched(h,m,['spend','income']):
        d,(s,i)=matched(h,m,['spend','income'])
        cross.append(['Households','Spending grew faster than income.' if s>i and s>0 else 'Income and spending moved at different rates.' if s!=i else 'Spending matched income growth.',f'Real spending {signed(s)}% vs. real income {signed(i)}% over a year. '+('A lasting gap can put pressure on savings.' if s>i else 'Income has kept pace with spending.'),'income'])
    if good('nfci','t10'):
        cross.append(['Financing','Credit conditions look '+('looser' if val('nfci')<0 else 'tighter')+' than average.',f'The Chicago Fed index was {signed(val("nfci"))}. '+(f'The 30-year mortgage rate was {val("mortgage"):.2f}%.' if good('mortgage') else f'The 10-year Treasury yielded {val("t10"):.2f}%.'),'nfci'])
    if good('t2','t10','curve'):
        gap=val('curve')
        shape='upward' if gap>0 else 'inverted' if gap<0 else 'flat'
        cross.append(['Bonds',f'The 2-to-10-year curve is {shape}.',
                      f'The 10-year minus 2-year spread measured {signed(gap,0)} basis points on {per("curve")}.','curve'])
    return dict(lead=lead+'.',summary=' '.join(lines),links=details,cross=cross)

# First screen and HTML
from html import escape

def preview(payload):
    # A text-first version for email/file previews and browsers that block JavaScript.
    m,read=payload['metrics'],payload['read']
    def show(k,label):
        r=m[k]
        if r['status']!='ok':
            value='Unavailable'
        else:
            prefix=f"{r['lo']:.2f}–" if r['lo'] is not None else ''
            value=prefix+format(r['value'],('.'+str(r['dp'])+'f'))+r['unit']
        return (label,value,r['period'])
    values=[show('gdp','Real GDP · annualized'),show('cpi','CPI · annual'),show('unemp','Unemployment'),
            show('jobs','Monthly payroll change'),show('pce','PCE · annual'),show('target','Fed target rate'),show('t10','10-year Treasury')]
    values.append(show('mortgage','30-year fixed mortgage'))
    tiles=''.join(f'<div class="tile"><b>{escape(a)}</b><span class="quote">{escape(b)}</span><small>{escape(c)}</small></div>' for a,b,c in values)
    text=''.join(f'<div class="digest"><b class="label">{escape(g)}</b><p><strong>{escape(t)}</strong> {escape(p)}</p></div>' for g,t,p,_ in read['cross'])
    schedule=''.join(f'<p class="note"><b>{escape(e["date"])} {escape(e["time"])} {"ET" if e["time"] else ""}</b> · {escape(e["name"])}</p>' for e in payload['events'][:4])
    return (f'<div class="intro"><div class="eyebrow">U.S. economic briefing · {escape(payload["stamp"])}</div>'
            f'<h1>{escape(read["lead"])}</h1><p>{escape(read["summary"])}</p></div><div class="tiles">{tiles}</div>'
            f'<div class="split"><div class="panel"><h2>What the numbers mean</h2>{text}</div>'
            f'<div class="panel"><h2>Selected releases</h2>{schedule or "<p>Check official schedules.</p>"}</div></div>'
            '<p class="note">Select a figure for its chart, methodology and original source. '
            'This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.</p>')

def render(payload,warning=''):
    data=json.dumps(payload,separators=(',',':'),allow_nan=False,ensure_ascii=False)
    # Protect the JSON script boundary and escape any warning text.
    data=data.replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    banner='<p class="warning">'+escape(warning)+'</p>' if warning else ''
    return (TEMPLATE.replace('__PAYLOAD__',data).replace('__NOTICE__',banner).replace('__FALLBACK__',preview(payload)))

# Deployment checks
TEMPLATE=Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
HEADLINES=('gdp','cpi','unemp','jobs','pce','target','t10','mortgage')

def check(model):
    """Stop publication on serious gaps. The last deployed site stays online."""
    problems=[]
    if model.get('archived'):problems.append('archived report')
    metrics=model['metrics']
    for k in HEADLINES:
        r=metrics.get(k,{})
        if r.get('status')!='ok' or r.get('value') is None or not r.get('date'):
            problems.append('missing or delayed '+k)
    minimum=math.ceil(len(SCHEMA)*0.8)
    if model['good']<minimum:problems.append(f"only {model['good']} current indicators, minimum {minimum}")
    if problems:raise ValueError('Publication stopped. '+', '.join(problems)+'. Check source availability and FRED_API_KEY.')
    for k in ('jobs','unemp','cpi','pce','t10','mortgage'):
        if len(metrics[k]['series'])<3:raise ValueError('Too little history for '+k)
    for k in ['unemp','mortgage']:
        if not 0<=metrics[k]['value']<=100:raise ValueError('Unexpected units for '+k)
    if not 0<=metrics['target']['value']-metrics['target']['lo']<10:
        raise ValueError('Unexpected policy range')
    if len(model['markets']['rows'])!=len(FUNDS):raise ValueError('Missing market links')
    if any(u in model['stamp'] for u in ('<','>')):raise ValueError('Invalid timestamp')
    return model

def publish(model,folder,preview=False):
    if not preview:check(model)
    msg='Preview from '+model['asof']+'. Scheduled refreshes start only after the site is deployed.' if preview else ''
    html=render(model,msg)
    if any(marker in html for marker in ('__NOTICE__','__FALLBACK__','__PAYLOAD__','SAVED_BRIEF','get_ipython','google.colab','application/octet-stream','yfinance','FRED_API_KEY')):
        raise ValueError('Incomplete template or unintended content')
    secret=os.environ.get('FRED_API_KEY','').strip()
    if len(secret)>10 and secret in html:raise ValueError('A credential was found in output')
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    # Only public assets are ever copied to the deploy directory.
    assets={'index.html':html,'updated.json':json.dumps({'updatedAt':model['updatedAt'],'coverage':model['good']}),
            'robots.txt':'User-agent: *\nDisallow: /\n'}
    for name,data in assets.items():
        tmp=folder/(name+'.tmp')
        tmp.write_text(data,encoding='utf-8')
        tmp.replace(folder/name)

def month_record(model):
    """One point-in-time reading per headline for subsequent comparisons."""
    return {
        "asof": model["asof"],"updatedAt": model["updatedAt"],
        "readings": {k:{field:model["metrics"][k][field] for field in
            ("name","date","period","value","lo","unit","sid","agency","sources")}
            for k in HEADLINES}
    }

def attach_history(model,root):
    key=model['asof'][:7]
    current=root/'history'/(key+'.json')
    # Use this month's first report when available. On a new month's opening
    # run show the last available baseline until the first one is saved.
    for path in sorted((root/'history').glob('????-??.json'),reverse=True):
        if path.stem>key:continue
        try:
            ref=json.loads(path.read_text(encoding='utf-8'))
            stamp=date.fromisoformat(ref['asof'])
            if stamp.isoformat()[:7]!=path.stem or ref['asof']>model['asof']:continue
            if datetime.fromisoformat(ref['updatedAt'])>=datetime.fromisoformat(model['updatedAt']):continue
            items={}
            for k in HEADLINES:
                refval=ref['readings'][k]
                if refval['sid']!=model['metrics'][k]['sid']:break
                if not math.isfinite(refval['value']):break
                if k=='target' and (refval['lo'] is None or not math.isfinite(refval['lo'])):break
                day=date.fromisoformat(refval['date'])
                items[k]={'period':period(day,model['metrics'][k]['freq']),'value':refval['value'],'lo':refval['lo']}
            if len(items)==len(HEADLINES):
                model['baseline']={'asof':stamp.isoformat(),'readings':items}
                break
        except (OSError,KeyError,TypeError,ValueError):continue
    return not current.exists()

def send_reference(model):
    import base64
    # This optional Actions output contains public figures only. The isolated
    # archive job can create a new month, but never replaces an existing file.
    output=os.environ.get('GITHUB_OUTPUT')
    if output:
        data=(json.dumps(month_record(model),indent=2,ensure_ascii=False)+'\n').encode()
        with open(output,'a',encoding='utf-8') as f:
            f.write('reference='+base64.b64encode(data).decode('ascii')+'\n')
            f.write('month='+model['asof'][:7]+'\n')

def main():
    model=build(pull(datetime.now(EAST)))
    print(model['stamp'],model['good'],'usable indicators of',len(SCHEMA))
    excluded=[r['id'] for r in model['metrics'].values() if r['status']!='ok']
    if excluded:print('Flagged readings',', '.join(excluded))
    root=Path(__file__).resolve().parent
    should_archive=attach_history(model,root)
    publish(model,root/'_site')
    if should_archive:send_reference(model)
    print('Ready to publish. The report contains',len(model['events']),'scheduled events.')

if __name__=='__main__':
    try:main()
    except ValueError as e:
        # Print known validation messages only. Do not print raw HTTP request details.
        if str(e).startswith('Publication stopped.'):print(str(e),file=sys.stderr)
        else:print('Build rejected by the data quality checks.',file=sys.stderr)
        sys.exit(1)

