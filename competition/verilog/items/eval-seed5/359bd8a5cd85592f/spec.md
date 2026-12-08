Write a synthesizable Verilog module named `stage_a6701a`.

Ports:
- input        clk
- input         rst_n
- input         x
- output        y

Behaviour: a Moore state machine with 3 states S0..S2, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 1 | S2 | S2 |
| S1 | 0 | S2 | S0 |
| S2 | 0 | S2 | S1 |

Example: starting in S0 (just after reset), `x` = 1, 1, 0, 0, 0, 0 on six successive rising edges gives `y` = 0, 0, 0, 0, 0, 0 after those edges.
