Write a synthesizable Verilog module named `path_bcf0ff`.

Ports:
- input        clk
- input         rst
- input         a
- output [1:0]  q

Behaviour: a Moore state machine with 3 states S0..S2, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `a` sampled on that edge. The output `q` depends only on the current state (column `q`). `rst` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `a`. The state encoding is up to you.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 2'b10 | S1 | S2 |
| S1 | 2'b00 | S1 | S2 |
| S2 | 2'b10 | S2 | S1 |

Example: starting in S0 (just after reset), `a` = 0, 0, 0, 1, 0, 0 on six successive rising edges gives `q` = 2'b00, 2'b00, 2'b00, 2'b10, 2'b10, 2'b10 after those edges.
