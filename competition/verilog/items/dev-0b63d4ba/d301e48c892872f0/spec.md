Write a synthesizable Verilog module named `block_1f4414`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  x
- output [1:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 2'b11 | S1 | S3 | S2 | S1 |
| S1 | 2'b01 | S1 | S0 | S1 | S1 |
| S2 | 2'b10 | S2 | S0 | S0 | S1 |
| S3 | 2'b01 | S0 | S1 | S0 | S3 |

Example: starting in S0 (just after reset), `x` = 2'b00, 2'b10, 2'b00, 2'b11, 2'b11, 2'b00 on six successive rising edges gives `y` = 2'b01, 2'b01, 2'b01, 2'b01, 2'b01, 2'b01 after those edges.
