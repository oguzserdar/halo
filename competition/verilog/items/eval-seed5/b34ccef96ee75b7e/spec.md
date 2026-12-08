Write a synthesizable Verilog module named `engine_09ec35`.

Ports:
- input        clk
- input         clr
- input  [1:0]  sel
- output        z

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr` (synchronous, active high) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 1 | S1 | S3 | S0 | S3 |
| S1 | 0 | S1 | S1 | S0 | S2 |
| S2 | 0 | S1 | S1 | S2 | S0 |
| S3 | 1 | S1 | S3 | S4 | S4 |
| S4 | 1 | S3 | S4 | S2 | S4 |

Example: starting in S0 (just after reset), `sel` = 2'b10, 2'b10, 2'b00, 2'b10, 2'b00, 2'b11 on six successive rising edges gives `z` = 1, 1, 0, 1, 0, 0 after those edges.
