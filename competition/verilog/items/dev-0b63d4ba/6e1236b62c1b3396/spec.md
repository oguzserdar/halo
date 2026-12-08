Write a synthesizable Verilog module named `cell_2ed738`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  x
- output [2:0]  y

Behaviour: a Moore state machine with 3 states S0..S2, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b010 | S0 | S2 | S0 | S1 |
| S1 | 3'b011 | S1 | S1 | S2 | S1 |
| S2 | 3'b111 | S1 | S2 | S2 | S2 |

Example: starting in S0 (just after reset), `x` = 2'b11, 2'b00, 2'b10, 2'b11, 2'b01, 2'b00 on six successive rising edges gives `y` = 3'b011, 3'b011, 3'b111, 3'b111, 3'b111, 3'b011 after those edges.
