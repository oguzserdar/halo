Write a synthesizable Verilog module named `logic_c105bc`.

Ports:
- input        clk
- input         clr_n
- input  [1:0]  sel
- output        z

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S0 | S0 | S0 | S5 |
| S1 | 1 | S1 | S3 | S5 | S5 |
| S2 | 1 | S2 | S3 | S0 | S4 |
| S3 | 1 | S2 | S0 | S5 | S4 |
| S4 | 1 | S2 | S1 | S3 | S0 |
| S5 | 1 | S3 | S1 | S2 | S0 |

Example: starting in S0 (just after reset), `sel` = 2'b10, 2'b10, 2'b00, 2'b00, 2'b00, 2'b00 on six successive rising edges gives `z` = 0, 0, 0, 0, 0, 0 after those edges.
