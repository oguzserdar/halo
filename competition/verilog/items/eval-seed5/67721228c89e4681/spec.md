Write a synthesizable Verilog module named `core_d16d43`.

Ports:
- input        clk
- input         clr
- input  [1:0]  sel
- output        z

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr` (synchronous, active high) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S3 | S2 | S0 | S3 |
| S1 | 1 | S1 | S1 | S0 | S3 |
| S2 | 0 | S2 | S1 | S4 | S2 |
| S3 | 1 | S2 | S3 | S1 | S1 |
| S4 | 1 | S1 | S0 | S0 | S1 |

Example: starting in S0 (just after reset), `sel` = 2'b10, 2'b01, 2'b11, 2'b10, 2'b11, 2'b10 on six successive rising edges gives `z` = 0, 0, 0, 1, 1, 0 after those edges.
