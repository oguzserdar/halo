Write a synthesizable Verilog module named `engine_112573`.

Ports:
- input        clk
- input         reset_n
- input  [1:0]  ctl
- output        flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S4 | S3 | S3 | S1 |
| S1 | 0 | S0 | S5 | S3 | S3 |
| S2 | 0 | S2 | S0 | S1 | S4 |
| S3 | 1 | S5 | S2 | S2 | S0 |
| S4 | 1 | S3 | S0 | S0 | S4 |
| S5 | 1 | S2 | S0 | S2 | S1 |

Example: starting in S0 (just after reset), `ctl` = 2'b00, 2'b00, 2'b00, 2'b00, 2'b10, 2'b11 on six successive rising edges gives `flags` = 1, 1, 1, 0, 0, 1 after those edges.
