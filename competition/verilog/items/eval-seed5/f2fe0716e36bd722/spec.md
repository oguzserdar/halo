Write a synthesizable Verilog module named `stage_9d2de1`.

Ports:
- input        clk
- input         rst_n
- input         x
- output [1:0]  y

Behaviour: a Moore state machine with 4 states S0..S3, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 2'b11 | S1 | S2 |
| S1 | 2'b10 | S3 | S0 |
| S2 | 2'b01 | S0 | S3 |
| S3 | 2'b11 | S2 | S0 |

Example: starting in S0 (just after reset), `x` = 0, 1, 1, 0, 0, 1 on six successive rising edges gives `y` = 2'b10, 2'b11, 2'b01, 2'b11, 2'b10, 2'b11 after those edges.
