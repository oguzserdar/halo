Write a synthesizable Verilog module named `cell_48ff3d`.

Ports:
- input        clk
- input         rst
- input  [1:0]  a
- output        q

Behaviour: a Moore state machine with 4 states S0..S3, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `a` sampled on that edge. The output `q` depends only on the current state (column `q`). `rst` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `a`. The state encoding is up to you.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S0 | S2 | S2 | S3 |
| S1 | 0 | S1 | S1 | S0 | S3 |
| S2 | 1 | S1 | S2 | S1 | S0 |
| S3 | 0 | S2 | S1 | S2 | S1 |

Example: starting in S0 (just after reset), `a` = 2'b10, 2'b00, 2'b11, 2'b00, 2'b00, 2'b01 on six successive rising edges gives `q` = 1, 0, 0, 1, 0, 0 after those edges.
