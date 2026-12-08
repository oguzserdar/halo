Write a synthesizable Verilog module named `engine_91fbc6`.

Ports:
- input        clk
- input         clr_n
- input         sel
- output [1:0]  z

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 2'b11 | S2 | S0 |
| S1 | 2'b11 | S4 | S3 |
| S2 | 2'b11 | S0 | S5 |
| S3 | 2'b11 | S4 | S2 |
| S4 | 2'b11 | S3 | S1 |
| S5 | 2'b10 | S0 | S1 |

Example: starting in S0 (just after reset), `sel` = 0, 0, 0, 1, 1, 0 on six successive rising edges gives `z` = 2'b11, 2'b11, 2'b11, 2'b10, 2'b11, 2'b11 after those edges.
