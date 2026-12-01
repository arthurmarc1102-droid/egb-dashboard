# Download test, round 11, 2026-12-01 22:33 UTC

## Fit of the Bundesbank curve on German bonds, days before 1 June 2022 (clean price and yield only)

- 130 German bonds in the auction archive and the Eurex baskets, 3025 days of curve parameters from 2015-01-02 to 2026-12-01
- 23713 bond-days computed in 577 s; 16036 left out (no first-coupon shape gives the published yield); downloads failed: 78 ["DE0001137487 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001137495 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001104602 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001104610 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001104628 (RuntimeError('download failed: https://api.statistiken.bundesbank."]
- 1148 days kept from round 8, 1673 earlier days added: 2821 days in the file
- 1673 days with at least 5 bonds, from 2015-01-08 to 2022-05-31; bonds per day: 5 to 38, median 12
- root mean square by day, bp: median 1.62, 90 % 2.83, 99 % 3.95, 99.9 % 6.73, highest 13.06
- mean by day in absolute value, bp: median 0.54, 90 % 1.36, 99 % 2.29, 99.9 % 3.55, highest 3.79

By year: days, bonds per day (median), median root mean square, median absolute mean

- 2015: 124 days, 5 bonds, rms 2.05 bp, |mean| 0.78 bp
- 2016: 208 days, 6 bonds, rms 2.24 bp, |mean| 0.90 bp
- 2017: 233 days, 7 bonds, rms 1.96 bp, |mean| 0.94 bp
- 2018: 248 days, 10 bonds, rms 1.48 bp, |mean| 0.63 bp
- 2019: 250 days, 13 bonds, rms 1.22 bp, |mean| 0.23 bp
- 2020: 254 days, 17 bonds, rms 1.28 bp, |mean| 0.33 bp
- 2021: 253 days, 25 bonds, rms 1.78 bp, |mean| 0.51 bp
- 2022: 103 days, 29 bonds, rms 3.03 bp, |mean| 0.64 bp

Days on which the curve stands far from the bonds (|mean| above 3 bp or root mean square above 6 bp): date, bonds, mean, root mean square

- 2016-07-14: 5 bonds, mean +3.55 bp, rms 4.76 bp
- 2018-07-13: 11 bonds, mean +3.46 bp, rms 3.64 bp
- 2020-01-27: 18 bonds, mean +3.79 bp, rms 4.92 bp
- 2020-08-25: 16 bonds, mean -1.52 bp, rms 13.06 bp
- 2022-04-29: 30 bonds, mean +2.75 bp, rms 6.73 bp
- 2022-05-02: 28 bonds, mean +2.32 bp, rms 6.33 bp
- total: 6 days of 1673
