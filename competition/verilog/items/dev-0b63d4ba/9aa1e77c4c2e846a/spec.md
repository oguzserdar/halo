Write a synthesizable Verilog module named `path_f47667`.

Ports:
- input        clk
- input         clr_n
- input  [1:0]  sel
- output [1:0]  z

Behaviour: a Moore state machine with 5 states S0..S4, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 2'b10 | S2 | S0 | S4 | S2 |
| S1 | 2'b11 | S2 | S0 | S3 | S2 |
| S2 | 2'b00 | S1 | S1 | S0 | S1 |
| S3 | 2'b01 | S4 | S0 | S4 | S1 |
| S4 | 2'b10 | S3 | S0 | S2 | S3 |

Example: starting in S0 (just after reset), `sel` = 2'b10, 2'b01, 2'b10, 2'b00, 2'b10, 2'b11 on six successive rising edges gives `z` = 2'b10, 2'b10, 2'b10, 2'b01, 2'b10, 2'b01 after those edges.
