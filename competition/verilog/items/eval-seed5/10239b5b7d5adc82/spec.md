Write a synthesizable Verilog module named `logic_14df20`.

Ports:
- input        clk
- input         clr
- input         sel
- output [2:0]  z

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `sel` sampled on that edge. The output `z` depends only on the current state (column `z`). `clr` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `sel`. The state encoding is up to you.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 3'b001 | S3 | S1 |
| S1 | 3'b110 | S2 | S0 |
| S2 | 3'b010 | S0 | S4 |
| S3 | 3'b101 | S0 | S2 |
| S4 | 3'b000 | S2 | S5 |
| S5 | 3'b111 | S1 | S0 |

Example: starting in S0 (just after reset), `sel` = 1, 1, 0, 1, 0, 0 on six successive rising edges gives `z` = 3'b110, 3'b001, 3'b101, 3'b010, 3'b001, 3'b101 after those edges.
