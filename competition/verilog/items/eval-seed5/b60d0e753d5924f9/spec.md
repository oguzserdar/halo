Write a synthesizable Verilog module named `block_1bab05`.

Ports:
- input        clk
- input         reset_n
- input         ctl
- output [2:0]  flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 0 | next if `ctl` = 1 |
|---|---|---|---|
| S0 | 3'b101 | S0 | S4 |
| S1 | 3'b101 | S2 | S0 |
| S2 | 3'b001 | S4 | S4 |
| S3 | 3'b000 | S4 | S0 |
| S4 | 3'b110 | S3 | S1 |

Example: starting in S0 (just after reset), `ctl` = 1, 0, 1, 0, 1, 1 on six successive rising edges gives `flags` = 3'b110, 3'b000, 3'b101, 3'b101, 3'b110, 3'b101 after those edges.
