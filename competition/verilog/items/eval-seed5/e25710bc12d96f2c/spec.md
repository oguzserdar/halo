Write a synthesizable Verilog module named `engine_2c7f52`.

Ports:
- input        clk
- input         rst
- input         a
- output [2:0]  q

Behaviour: a Moore state machine with 4 states S0..S3, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `a` sampled on that edge. The output `q` depends only on the current state (column `q`). `rst` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `a`. The state encoding is up to you.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 3'b100 | S2 | S1 |
| S1 | 3'b100 | S0 | S3 |
| S2 | 3'b110 | S0 | S1 |
| S3 | 3'b101 | S0 | S1 |

Example: starting in S0 (just after reset), `a` = 0, 1, 1, 1, 0, 1 on six successive rising edges gives `q` = 3'b110, 3'b100, 3'b101, 3'b100, 3'b100, 3'b100 after those edges.
