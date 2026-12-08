Write a synthesizable Verilog module named `path_15228a`.

Ports:
- input        clk
- input         clr
- input         sel
- output [2:0]  z

Behaviour: a Moore state machine with 3 states S0..S2, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 3'b001 | S1 | S1 |
| S1 | 3'b111 | S0 | S2 |
| S2 | 3'b100 | S2 | S1 |

Example: starting in S0 (just after reset), `sel` = 1, 1, 1, 1, 1, 1 on six successive rising edges gives `z` = 3'b111, 3'b100, 3'b111, 3'b100, 3'b111, 3'b100 after those edges.
