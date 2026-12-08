Write a synthesizable Verilog module named `engine_60e56a`.

Ports:
- input        clk
- input         rst_n
- input         x
- output        y

Behaviour: a Moore state machine with 5 states S0..S4, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 1 | S1 | S3 |
| S1 | 0 | S0 | S2 |
| S2 | 1 | S2 | S4 |
| S3 | 1 | S2 | S3 |
| S4 | 0 | S3 | S1 |

Example: starting in S0 (just after reset), `x` = 0, 1, 0, 0, 0, 1 on six successive rising edges gives `y` = 0, 1, 1, 1, 1, 0 after those edges.
