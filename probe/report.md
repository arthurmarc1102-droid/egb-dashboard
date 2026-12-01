# Download test, round 7, 2026-12-01 21:44 UTC

## ECB dataset FM: benchmark government bond yields

- FAILED euro area 10-year benchmark yield, business daily: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.BB.U2_10Y.YLD?lastNObservations=2&format=csvdata)
- FAILED euro area 10-year benchmark yield, daily: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.BB.U2_10Y.YLD?lastNObservations=2&format=csvdata)
- FAILED Italy 10-year, monthly, ECB provider: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/FM/M.IT.EUR.4F.BB.IT10YT_RR.YLD?lastNObservations=2&format=csvdata)
- FAILED every business-daily benchmark bond series, any country and provider: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/FM/B..EUR..BB..YLD?lastNObservations=2&format=csvdata)
- FAILED every daily benchmark bond series, any country and provider: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/FM/D..EUR..BB..YLD?lastNObservations=2&format=csvdata)
- FAILED Italy, any frequency, any provider, benchmark bonds: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/FM/.IT.EUR..BB..?lastNObservations=2&format=csvdata)
- FAILED Austria, any frequency, any provider, benchmark bonds: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/FM/.AT.EUR..BB..?lastNObservations=2&format=csvdata)
- FAILED Italy, business daily, any instrument: <HTTPError 400: 'Bad Request'> (https://data-api.ecb.europa.eu/service/data/FM/B.IT....?lastNObservations=2&format=csvdata)
- FAILED Italy, daily, any instrument: <HTTPError 400: 'Bad Request'> (https://data-api.ecb.europa.eu/service/data/FM/D.IT....?lastNObservations=2&format=csvdata)

## ECB dataset IRS: long-term interest rate statistics (convergence criterion)

- OK Italy, any frequency: 1063 bytes in 0.7 s, 1 series, 2 rows
  - IRS.M.IT.L.L40.CI.0000.EUR.N.Z | Long-term interest rate for convergence purposes - Euro | 2 obs 2026-09 to 2026-10, last 4.68
- FAILED daily, any country: <HTTPError 404: 'Not Found'> (https://data-api.ecb.europa.eu/service/data/IRS/D..L.L40.CI.0000.EUR.N.Z?lastNObservations=2&format=csvdata)

## ECB dataset YC: is there a curve by country?

- OK yield curve parameters, any area, 10-year spot rate: 1560 bytes in 1.4 s, 1 series, 2 rows
  - YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y | AAA yield curve - 10-year spot rate | 2 obs 2026-11-27 to 2026-11-30, last 3.3090142346
