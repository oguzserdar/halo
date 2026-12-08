Write a synthesizable Verilog module named `engine_eecd9c`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  x
- output        y

Sequential circuit, rising edge of `clk`. It has 6 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 1 | S5 | S4 | S2 | S1 |
| S1 | 1 | S2 | S4 | S2 | S4 |
| S2 | 0 | S3 | S2 | S2 | S0 |
| S3 | 0 | S4 | S5 | S2 | S4 |
| S4 | 0 | S1 | S0 | S3 | S3 |
| S5 | 1 | S4 | S4 | S3 | S1 |

Example: starting in S0 (just after reset), `x` = 2'b10, 2'b10, 2'b11, 2'b01, 2'b10, 2'b01 on six successive rising edges gives `y` = 0, 0, 1, 0, 0, 1 after those edges.
