# Download test, round 8, 2026-12-01 21:47 UTC

## Fit of the Bundesbank curve on German bonds, day by day since 2015

- 130 German bonds in the auction archive and the Eurex baskets, 3025 days of curve parameters from 2015-01-02 to 2026-12-01
- 66543 bond-days computed in 667 s; 2786 left out (no first-coupon shape gives the published yield); downloads failed: 27 ["DE0001137487 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001137495 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001104602 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001104610 (RuntimeError('download failed: https://api.statistiken.bundesbank.", "DE0001104628 (RuntimeError('download failed: https://api.statistiken.bundesbank."]
- 1148 days with at least 5 bonds, from 2022-06-01 to 2026-12-01; bonds per day: 23 to 68, median 60
- root mean square by day, bp: median 3.20, 90 % 4.37, 99 % 6.32, 99.9 % 10.55, highest 16.06
- mean by day in absolute value, bp: median 0.12, 90 % 0.37, 99 % 2.46, 99.9 % 8.70, highest 15.54

By year: days, bonds per day (median), median root mean square, median absolute mean

- 2022: 151 days, 50 bonds, rms 4.13 bp, |mean| 0.21 bp
- 2023: 255 days, 52 bonds, rms 3.37 bp, |mean| 0.14 bp
- 2024: 254 days, 58 bonds, rms 3.32 bp, |mean| 0.21 bp
- 2025: 253 days, 63 bonds, rms 3.14 bp, |mean| 0.07 bp
- 2026: 235 days, 66 bonds, rms 2.63 bp, |mean| 0.06 bp

Days on which the curve stands far from the bonds (|mean| above 3 bp or root mean square above 6 bp): date, bonds, mean, root mean square

- 2022-10-05: 46 bonds, mean -15.54 bp, rms 16.06 bp
- 2022-10-21: 45 bonds, mean -0.46 bp, rms 6.08 bp
- 2022-10-28: 45 bonds, mean -0.34 bp, rms 6.32 bp
- 2022-11-08: 51 bonds, mean +2.89 bp, rms 7.92 bp
- 2022-11-09: 52 bonds, mean +2.91 bp, rms 7.60 bp
- 2022-11-10: 51 bonds, mean +3.46 bp, rms 7.96 bp
- 2023-04-06: 47 bonds, mean +5.12 bp, rms 10.01 bp
- 2023-05-31: 52 bonds, mean -3.55 bp, rms 6.94 bp
- 2024-08-05: 64 bonds, mean +1.76 bp, rms 6.39 bp
- 2024-08-12: 64 bonds, mean +2.45 bp, rms 8.10 bp
- 2026-08-27: 67 bonds, mean +8.47 bp, rms 10.31 bp
- 2026-08-28: 67 bonds, mean +8.51 bp, rms 10.32 bp
- 2026-09-01: 67 bonds, mean +8.70 bp, rms 10.55 bp
- total: 13 days of 1148
