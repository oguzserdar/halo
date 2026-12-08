Write a synthesizable Verilog module named `cell_340a7e`.

Ports:
- input        clk
- input         reset_n
- input  [1:0]  ctl
- output [2:0]  flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b111 | S3 | S1 | S2 | S0 |
| S1 | 3'b100 | S3 | S3 | S3 | S1 |
| S2 | 3'b100 | S1 | S3 | S2 | S3 |
| S3 | 3'b010 | S2 | S3 | S1 | S2 |

Example: starting in S0 (just after reset), `ctl` = 2'b11, 2'b00, 2'b00, 2'b01, 2'b01, 2'b10 on six successive rising edges gives `flags` = 3'b111, 3'b010, 3'b100, 3'b010, 3'b010, 3'b100 after those edges.
