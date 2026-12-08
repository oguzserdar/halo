Write a synthesizable Verilog module named `unit_f5ac96`.

Ports:
- input        clk
- input         reset
- input  [1:0]  ctl
- output [2:0]  flags

Behaviour: a Moore state machine with 3 states S0..S2, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `ctl` sampled on that edge. The output `flags` depends only on the current state (column `flags`). `reset` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `ctl`. The state encoding is up to you.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b011 | S0 | S1 | S1 | S2 |
| S1 | 3'b101 | S2 | S1 | S2 | S1 |
| S2 | 3'b111 | S1 | S0 | S1 | S2 |

Example: starting in S0 (just after reset), `ctl` = 2'b01, 2'b00, 2'b00, 2'b10, 2'b00, 2'b00 on six successive rising edges gives `flags` = 3'b101, 3'b111, 3'b101, 3'b111, 3'b101, 3'b111 after those edges.
