Write a synthesizable Verilog module named `stage_751962`.

Ports:
- input        clk
- input         reset_n
- input  [1:0]  ctl
- output [1:0]  flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 2'b11 | S2 | S3 | S5 | S4 |
| S1 | 2'b10 | S3 | S1 | S4 | S3 |
| S2 | 2'b00 | S5 | S4 | S5 | S5 |
| S3 | 2'b10 | S2 | S3 | S5 | S0 |
| S4 | 2'b00 | S5 | S4 | S0 | S5 |
| S5 | 2'b10 | S5 | S1 | S1 | S1 |

Example: starting in S0 (just after reset), `ctl` = 2'b10, 2'b10, 2'b00, 2'b01, 2'b00, 2'b10 on six successive rising edges gives `flags` = 2'b10, 2'b10, 2'b10, 2'b10, 2'b00, 2'b10 after those edges.
