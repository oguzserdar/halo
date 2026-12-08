Write a synthesizable Verilog module named `engine_52233b`.

Ports:
- input        clk
- input         rst_n
- input         x
- output [2:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 3'b000 | S1 | S2 |
| S1 | 3'b111 | S2 | S0 |
| S2 | 3'b010 | S0 | S3 |
| S3 | 3'b001 | S1 | S3 |

Example: starting in S0 (just after reset), `x` = 0, 1, 0, 0, 0, 1 on six successive rising edges gives `y` = 3'b111, 3'b000, 3'b111, 3'b010, 3'b000, 3'b010 after those edges.
