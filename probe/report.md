# Download test, round 10, 2026-12-01 22:31 UTC

## Bundesbank prices by bond: what the interface answers by period and by series

- OK three series, last three weeks (what the daily update asks): 5692 bytes in 0.5 s; KCP: 16 values 2026-11-10 to 2026-12-01; KDP: 16 values 2026-11-10 to 2026-12-01; REN: 16 values 2026-11-10 to 2026-12-01
- OK three series, 2015 to today: 407787 bytes in 1.1 s; KCP: 3020 values 2015-01-02 to 2026-12-01; KDP: 1149 values 2022-06-01 to 2026-12-01; REN: 3021 values 2015-01-02 to 2026-12-01
- FAILED three series, 2015 to 31 May 2022: KeyError('observations') in 0.8 s
- OK clean price and yield, 2015 to 31 May 2022: 234193 bytes in 0.8 s; KCP: 1871 values 2015-01-02 to 2022-05-31; REN: 1872 values 2015-01-02 to 2022-05-31
- OK clean price alone, 2015 to 31 May 2022: 170759 bytes in 0.7 s; KCP: 1871 values 2015-01-02 to 2022-05-31
- FAILED three series, 2021 only: KeyError('observations') in 0.4 s
