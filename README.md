Economic Intelligence
=====================

[Open the U.S. economic briefing](https://jakemetzger0.github.io/economic-intelligence/)

An independent, noncommercial dashboard for readers who want to see the latest U.S. economic data and understand how the numbers relate. The report works on a phone or desktop. No account or notebook is needed to read the website.

Where to start
--------------

1. Read the summary and the eight headline figures. Check the date next to each figure. The date in the header shows when the sources were checked.
2. Select a number to see its history, source, units and interpretation. Use the search button or press / to find a series or fund.
3. Use Rates & money to compare Treasury yields or test a cash and mortgage scenario. Estimates use the inputs you enter.
4. Open Markets for separately supplied TradingView quotes. Times and delays vary by exchange. Calendar lists selected releases. Agency dates can change.
5. Open Sources & methods to see the formulas, gaps and time limits. CSV exports the economic readings. Print saves the current view via your browser.

Reading a change
----------------

A change from 3% to 4% is one percentage point or 100 basis points. GDP growth is annualized from one quarter. Annual CPI compares prices with the same month a year earlier. A decrease in the inflation rate can still mean rising prices.

The first successful report each month supplies a reference for later comparisons. The eight original headlines are stored in history/YYYY-MM.json. A new reading can reflect a different observation period, a revision or both. The full charts use the most recent data available at the time of each build.

How updates work
----------------

GitHub Actions checks for new data daily at 9:17 AM, 1:17 PM and 6:17 PM Eastern. Runs can be delayed. A page left open checks for a newer report every 15 minutes and when the tab becomes active. The report warns readers if the last successful check is more than 30 hours old.

A build must have all eight current headline readings and at least 44 of the 55 current indicators. Additional consistency checks protect the publication step. A failed build leaves the last successfully deployed page available. A missing release date or fund quote does not stop the economic report.

[Check the update history or run a manual refresh](https://github.com/JakeMetzger0/economic-intelligence/actions/workflows/publish.yml)

Maintenance
-----------

- The build runs on Python 3.11 or newer with the standard library and a system time zone database. Run `python3 -m unittest -v` for offline checks, then `python3 build.py` for the current report in `_site`. Serve that directory with `python3 -m http.server 8000 --directory _site` for a local preview.
- Public FRED CSV downloads are supported. If the downloads are limited, an owner may set a fresh `FRED_API_KEY` in Settings → Secrets and variables → Actions → New repository secret. A key enables the observations API and extra calendar dates. Keep credentials out of source files, issues, and site content.
- The build can read the repository. Only the deploy job can publish to Pages. A separate job after deployment records a new monthly comparison if absent. The comparison job requires write permission to repository contents and has no data provider credentials.
- If a schedule stops, check the Actions tab and enable the workflow. GitHub can disable public schedules after 60 days without repository activity. Check the latest failed step and the indicated source before changing validation thresholds.

Data credits
------------

The primary source is [FRED, Federal Reserve Bank of St. Louis](https://fred.stlouisfed.org/). Each detail view identifies the underlying agency and series. Other inputs include the [Bureau of Labor Statistics](https://www.bls.gov/), [Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates), [BEA](https://www.bea.gov/news/schedule) and [Federal Reserve](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). [TradingView](https://www.tradingview.com/) supplies market quotes when that view opens. Third-party data and marks belong to their providers. See [FRED data notices](https://fred.stlouisfed.org/legal/) and the [API terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html).

This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis. This dashboard is for education. No personalized advice or return forecast is provided.
