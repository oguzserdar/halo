Write a synthesizable Verilog module named `cell_9b7646`.

Ports:
- input        clk
- input         rst
- input         a
- output [2:0]  q

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `a` sampled on that edge. The output `q` depends only on the current state (column `q`). `rst` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `a`. The state encoding is up to you.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 3'b010 | S1 | S3 |
| S1 | 3'b110 | S5 | S2 |
| S2 | 3'b101 | S2 | S4 |
| S3 | 3'b010 | S2 | S0 |
| S4 | 3'b101 | S4 | S0 |
| S5 | 3'b110 | S3 | S3 |

Example: starting in S0 (just after reset), `a` = 1, 1, 0, 1, 0, 0 on six successive rising edges gives `q` = 3'b010, 3'b010, 3'b110, 3'b101, 3'b101, 3'b101 after those edges.
