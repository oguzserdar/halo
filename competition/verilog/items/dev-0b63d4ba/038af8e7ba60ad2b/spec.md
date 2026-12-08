Write a synthesizable Verilog module named `unit_f4b88f`.

Ports:
- input        clk
- input         rst
- input         x
- output [1:0]  y

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 2'b10 | S4 | S1 |
| S1 | 2'b00 | S2 | S3 |
| S2 | 2'b11 | S3 | S1 |
| S3 | 2'b10 | S2 | S3 |
| S4 | 2'b01 | S2 | S0 |

Example: starting in S0 (just after reset), `x` = 0, 1, 1, 0, 1, 1 on six successive rising edges gives `y` = 2'b01, 2'b10, 2'b00, 2'b11, 2'b00, 2'b10 after those edges.
