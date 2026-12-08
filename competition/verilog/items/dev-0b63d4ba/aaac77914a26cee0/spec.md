Write a synthesizable Verilog module named `unit_0dca99`.

Ports:
- input        clk
- input         clr
- input         sel
- output [1:0]  z

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 2'b00 | S4 | S2 |
| S1 | 2'b10 | S5 | S1 |
| S2 | 2'b01 | S1 | S5 |
| S3 | 2'b01 | S1 | S4 |
| S4 | 2'b11 | S0 | S0 |
| S5 | 2'b01 | S3 | S5 |

Example: starting in S0 (just after reset), `sel` = 1, 1, 0, 0, 1, 1 on six successive rising edges gives `z` = 2'b01, 2'b01, 2'b01, 2'b10, 2'b10, 2'b10 after those edges.
