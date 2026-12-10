# Brev ledger (estimate from box start and stop times; Brev's own balance is the authority)

Rate: Nebius-provider `gpu-h200-sxm.1gpu-16vcpu-200gb`, $6.48/h. Credits: $100. Times MST (UTC-7), 9-10 Dec 2026.

| box | work | from | to | min | USD |
|---|---|---|---|---|---|
| launchpad, massedcompute | failed to provision | - | - | 0 | 0 |
| halo-test-165430 | test + image pull | 16:54 | 17:16 | 22 | 2.38 |
| halo-test-165430 | failed runs (container name, request timeouts) | 17:44 | 18:49 | 65 | 7.02 |
| halo-test-165430 | train-dbx2 sampling | 18:49 | 00:49 | 360 | 38.88 |
| halo-test-165430 | restart to copy outputs | ~01:00 | ~01:20 | ~20 | ~2.16 |
| halo-test-165430 | restart, came back unhealthy, stopped | ~08:12 | ~08:27 | ~15 | ~1.62 |
| halo-sample-175232 | hint probe | 17:52 | ~19:00 | ~68 | ~7.34 |
| halo-sample-175232 | rationalization runs | ~19:05 | 22:44 | ~219 | ~23.65 |
| halo-sample-175232 | restart, came back unhealthy, stopped | ~22:55 | ~23:05 | ~10 | ~1.08 |
| halo-sample-081428 | created, ssh not ready, deleted | 08:14 | 08:21 | 7 | 0.76 |
| halo-sample-082136 | in-distribution dev eval (official killed) | 08:22 | 09:17 | 55 | 5.94 |
| halo-sample-140331 | part B dev eval (copy back retried, then stopped) | 14:03 | 15:04 | 61 | 6.59 |
| **total** | | | | | **~97.4** |
