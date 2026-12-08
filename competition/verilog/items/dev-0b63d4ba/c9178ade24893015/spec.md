Write a synthesizable Verilog module named `block_b0b80a`.

Ports:
- input        clk
- input         reset
- input         ctl
- output [1:0]  flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 0 | next if `ctl` = 1 |
|---|---|---|---|
| S0 | 2'b00 | S1 | S0 |
| S1 | 2'b01 | S1 | S2 |
| S2 | 2'b01 | S0 | S1 |

Example: starting in S0 (just after reset), `ctl` = 1, 1, 0, 0, 0, 1 on six successive rising edges gives `flags` = 2'b00, 2'b00, 2'b01, 2'b01, 2'b01, 2'b01 after those edges.
