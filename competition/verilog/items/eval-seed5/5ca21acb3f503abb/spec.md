Write a synthesizable Verilog module named `cell_8a9f07`.

Ports:
- input        clk
- input         clr
- input         sel
- output [1:0]  z

Sequential circuit, rising edge of `clk`. It has 4 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr` (synchronous, active high) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 2'b00 | S3 | S2 |
| S1 | 2'b10 | S1 | S2 |
| S2 | 2'b01 | S0 | S1 |
| S3 | 2'b11 | S2 | S3 |

Example: starting in S0 (just after reset), `sel` = 0, 0, 0, 1, 1, 0 on six successive rising edges gives `z` = 2'b11, 2'b01, 2'b00, 2'b01, 2'b10, 2'b10 after those edges.
