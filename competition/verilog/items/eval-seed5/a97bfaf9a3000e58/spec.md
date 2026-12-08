Write a synthesizable Verilog module named `stage_4505a9`.

Ports:
- input        clk
- input         rst
- input         x
- output [1:0]  y

Behaviour: a Moore state machine with 3 states S0..S2, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 2'b10 | S1 | S2 |
| S1 | 2'b10 | S2 | S2 |
| S2 | 2'b01 | S2 | S1 |

Example: starting in S0 (just after reset), `x` = 1, 1, 0, 0, 1, 1 on six successive rising edges gives `y` = 2'b01, 2'b10, 2'b01, 2'b01, 2'b10, 2'b01 after those edges.
