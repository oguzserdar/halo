Write a synthesizable Verilog module named `path_9f4271`.

Ports:
- input        clk
- input         reset
- input         ctl
- output [2:0]  flags

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `ctl` sampled on that edge. The output `flags` depends only on the current state (column `flags`). `reset` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `ctl`. The state encoding is up to you.

| state | `flags` | next if `ctl` = 0 | next if `ctl` = 1 |
|---|---|---|---|
| S0 | 3'b001 | S4 | S4 |
| S1 | 3'b100 | S2 | S0 |
| S2 | 3'b011 | S1 | S1 |
| S3 | 3'b001 | S5 | S0 |
| S4 | 3'b000 | S2 | S5 |
| S5 | 3'b101 | S1 | S3 |

Example: starting in S0 (just after reset), `ctl` = 1, 1, 0, 0, 1, 0 on six successive rising edges gives `flags` = 3'b000, 3'b101, 3'b100, 3'b011, 3'b100, 3'b011 after those edges.
