Write a synthesizable Verilog module named `stage_79740d`.

Ports:
- input        clk
- input         rst_n
- input         x
- output [1:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 2'b11 | S2 | S1 |
| S1 | 2'b01 | S3 | S3 |
| S2 | 2'b00 | S2 | S5 |
| S3 | 2'b00 | S4 | S3 |
| S4 | 2'b01 | S0 | S5 |
| S5 | 2'b11 | S4 | S3 |

Example: starting in S0 (just after reset), `x` = 1, 0, 0, 0, 1, 0 on six successive rising edges gives `y` = 2'b01, 2'b00, 2'b01, 2'b11, 2'b01, 2'b00 after those edges.
