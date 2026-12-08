Write a synthesizable Verilog module named `unit_8962a8`.

Ports:
- input        clk
- input         rst
- input         x
- output [2:0]  y

Behaviour: a Moore state machine with 5 states S0..S4, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 3'b011 | S1 | S4 |
| S1 | 3'b001 | S3 | S3 |
| S2 | 3'b010 | S3 | S4 |
| S3 | 3'b001 | S2 | S0 |
| S4 | 3'b111 | S1 | S3 |

Example: starting in S0 (just after reset), `x` = 1, 0, 0, 1, 0, 0 on six successive rising edges gives `y` = 3'b111, 3'b001, 3'b001, 3'b011, 3'b001, 3'b001 after those edges.
