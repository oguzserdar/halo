Write a synthesizable Verilog module named `cell_ebc215`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  x
- output [2:0]  y

Sequential circuit, rising edge of `clk`. It has 6 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b100 | S1 | S4 | S4 | S4 |
| S1 | 3'b101 | S3 | S1 | S1 | S5 |
| S2 | 3'b001 | S1 | S0 | S2 | S2 |
| S3 | 3'b011 | S3 | S3 | S5 | S5 |
| S4 | 3'b001 | S0 | S2 | S0 | S1 |
| S5 | 3'b101 | S0 | S5 | S4 | S0 |

Example: starting in S0 (just after reset), `x` = 2'b00, 2'b10, 2'b00, 2'b10, 2'b00, 2'b11 on six successive rising edges gives `y` = 3'b101, 3'b101, 3'b011, 3'b101, 3'b100, 3'b001 after those edges.
