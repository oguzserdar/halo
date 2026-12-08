Write a synthesizable Verilog module named `stage_a8246d`.

Ports:
- input        clk
- input         clr
- input  [1:0]  sel
- output        z

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `z`; the next state is looked up from the current state and `sel`. Reset `clr` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 1 | S0 | S2 | S2 | S3 |
| S1 | 1 | S2 | S1 | S2 | S2 |
| S2 | 0 | S2 | S3 | S3 | S1 |
| S3 | 1 | S1 | S2 | S3 | S1 |

Example: starting in S0 (just after reset), `sel` = 2'b11, 2'b01, 2'b11, 2'b10, 2'b00, 2'b10 on six successive rising edges gives `z` = 1, 0, 1, 0, 0, 1 after those edges.
