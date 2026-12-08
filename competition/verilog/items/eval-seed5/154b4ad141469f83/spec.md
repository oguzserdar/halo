Write a synthesizable Verilog module named `cell_2fc1cb`.

Ports:
- input        clk
- input         reset_n
- input  [1:0]  ctl
- output [2:0]  flags

Behaviour: a Moore state machine with 5 states S0..S4, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `ctl` sampled on that edge. The output `flags` depends only on the current state (column `flags`). `reset_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `ctl`. The state encoding is up to you.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b001 | S3 | S1 | S1 | S0 |
| S1 | 3'b101 | S4 | S2 | S1 | S4 |
| S2 | 3'b010 | S1 | S3 | S1 | S1 |
| S3 | 3'b111 | S4 | S4 | S3 | S1 |
| S4 | 3'b000 | S2 | S0 | S4 | S3 |

Example: starting in S0 (just after reset), `ctl` = 2'b00, 2'b10, 2'b01, 2'b11, 2'b00, 2'b00 on six successive rising edges gives `flags` = 3'b111, 3'b111, 3'b000, 3'b111, 3'b000, 3'b010 after those edges.
