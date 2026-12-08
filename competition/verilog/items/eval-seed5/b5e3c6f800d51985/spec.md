Write a synthesizable Verilog module named `block_6bc43f`.

Ports:
- input        clk
- input         reset_n
- input  [1:0]  ctl
- output [2:0]  flags

Behaviour: a Moore state machine with 4 states S0..S3, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `ctl` sampled on that edge. The output `flags` depends only on the current state (column `flags`). `reset_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `ctl`. The state encoding is up to you.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b111 | S1 | S1 | S2 | S0 |
| S1 | 3'b001 | S2 | S3 | S2 | S2 |
| S2 | 3'b011 | S1 | S0 | S2 | S2 |
| S3 | 3'b010 | S1 | S2 | S3 | S1 |

Example: starting in S0 (just after reset), `ctl` = 2'b11, 2'b00, 2'b11, 2'b11, 2'b00, 2'b11 on six successive rising edges gives `flags` = 3'b111, 3'b001, 3'b011, 3'b011, 3'b001, 3'b011 after those edges.
