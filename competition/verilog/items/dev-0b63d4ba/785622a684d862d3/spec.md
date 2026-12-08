Write a synthesizable Verilog module named `unit_952fd6`.

Ports:
- input        clk
- input         clr_n
- input  [1:0]  sel
- output [2:0]  z

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b101 | S0 | S5 | S3 | S0 |
| S1 | 3'b000 | S0 | S0 | S1 | S2 |
| S2 | 3'b111 | S3 | S1 | S3 | S2 |
| S3 | 3'b001 | S4 | S2 | S1 | S1 |
| S4 | 3'b101 | S4 | S5 | S3 | S5 |
| S5 | 3'b010 | S4 | S3 | S3 | S3 |

Example: starting in S0 (just after reset), `sel` = 2'b01, 2'b01, 2'b11, 2'b01, 2'b01, 2'b01 on six successive rising edges gives `z` = 3'b010, 3'b001, 3'b000, 3'b101, 3'b010, 3'b001 after those edges.
