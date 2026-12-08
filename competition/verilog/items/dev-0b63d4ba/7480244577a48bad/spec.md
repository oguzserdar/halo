Write a synthesizable Verilog module named `cell_bfce7a`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  x
- output [2:0]  y

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b110 | S4 | S3 | S5 | S2 |
| S1 | 3'b001 | S0 | S3 | S3 | S2 |
| S2 | 3'b000 | S3 | S4 | S3 | S1 |
| S3 | 3'b110 | S1 | S5 | S0 | S1 |
| S4 | 3'b010 | S0 | S2 | S3 | S0 |
| S5 | 3'b100 | S5 | S0 | S2 | S3 |

Example: starting in S0 (just after reset), `x` = 2'b00, 2'b11, 2'b00, 2'b00, 2'b01, 2'b11 on six successive rising edges gives `y` = 3'b010, 3'b110, 3'b010, 3'b110, 3'b110, 3'b001 after those edges.
