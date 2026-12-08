Write a synthesizable Verilog module named `cell_162273`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  x
- output [2:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b111 | S0 | S0 | S0 | S2 |
| S1 | 3'b110 | S3 | S0 | S2 | S0 |
| S2 | 3'b000 | S3 | S1 | S0 | S2 |
| S3 | 3'b110 | S2 | S1 | S2 | S2 |

Example: starting in S0 (just after reset), `x` = 2'b10, 2'b01, 2'b00, 2'b10, 2'b11, 2'b11 on six successive rising edges gives `y` = 3'b111, 3'b111, 3'b111, 3'b111, 3'b000, 3'b000 after those edges.
