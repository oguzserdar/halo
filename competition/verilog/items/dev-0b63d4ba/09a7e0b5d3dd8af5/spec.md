Write a synthesizable Verilog module named `core_b2626b`.

Ports:
- input        clk
- input         reset
- input  [1:0]  ctl
- output        flags

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `ctl` sampled on that edge. The output `flags` depends only on the current state (column `flags`). `reset` is a synchronous reset, active high: on a rising edge where it is active the machine goes to S0 regardless of `ctl`. The state encoding is up to you.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S3 | S3 | S3 | S5 |
| S1 | 1 | S1 | S0 | S1 | S3 |
| S2 | 1 | S5 | S2 | S4 | S5 |
| S3 | 1 | S4 | S3 | S1 | S4 |
| S4 | 1 | S3 | S0 | S2 | S3 |
| S5 | 0 | S0 | S5 | S0 | S3 |

Example: starting in S0 (just after reset), `ctl` = 2'b01, 2'b11, 2'b01, 2'b01, 2'b00, 2'b11 on six successive rising edges gives `flags` = 1, 1, 0, 1, 1, 1 after those edges.
