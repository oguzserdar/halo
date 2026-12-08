Write a synthesizable Verilog module named `block_2a2831`.

Ports:
- input        clk
- input         clr
- input  [1:0]  sel
- output        z

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S4 | S3 | S0 | S2 |
| S1 | 1 | S5 | S0 | S3 | S3 |
| S2 | 1 | S1 | S1 | S2 | S1 |
| S3 | 0 | S1 | S3 | S0 | S4 |
| S4 | 1 | S2 | S3 | S4 | S2 |
| S5 | 1 | S1 | S1 | S3 | S2 |

Example: starting in S0 (just after reset), `sel` = 2'b00, 2'b10, 2'b01, 2'b00, 2'b01, 2'b10 on six successive rising edges gives `z` = 1, 1, 0, 1, 0, 0 after those edges.
