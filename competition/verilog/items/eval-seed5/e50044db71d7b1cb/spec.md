Write a synthesizable Verilog module named `stage_9ecd84`.

Ports:
- input        clk
- input         rst_n
- input         a
- output        q

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `a` sampled on that edge. The output `q` depends only on the current state (column `q`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `a`. The state encoding is up to you.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 0 | S4 | S4 |
| S1 | 1 | S1 | S3 |
| S2 | 1 | S4 | S2 |
| S3 | 0 | S1 | S0 |
| S4 | 0 | S5 | S2 |
| S5 | 0 | S3 | S0 |

Example: starting in S0 (just after reset), `a` = 0, 1, 0, 0, 0, 0 on six successive rising edges gives `q` = 0, 1, 0, 0, 0, 1 after those edges.
