Write a synthesizable Verilog module named `cell_dfc28c`.

Ports:
- input        clk
- input         clr_n
- input         sel
- output        z

Behaviour: a Moore state machine with 4 states S0..S3, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 0 | S0 | S2 |
| S1 | 1 | S2 | S2 |
| S2 | 0 | S3 | S1 |
| S3 | 1 | S3 | S3 |

Example: starting in S0 (just after reset), `sel` = 0, 0, 1, 0, 0, 1 on six successive rising edges gives `z` = 0, 0, 0, 1, 1, 1 after those edges.
