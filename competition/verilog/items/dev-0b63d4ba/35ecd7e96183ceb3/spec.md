Write a synthesizable Verilog module named `cell_2982e8`.

Ports:
- input        clk
- input         clr_n
- input  [1:0]  sel
- output        z

Sequential circuit, rising edge of `clk`. It has 4 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 1 | S3 | S0 | S2 | S1 |
| S1 | 0 | S2 | S3 | S3 | S1 |
| S2 | 0 | S0 | S2 | S1 | S2 |
| S3 | 0 | S0 | S3 | S0 | S2 |

Example: starting in S0 (just after reset), `sel` = 2'b11, 2'b00, 2'b11, 2'b01, 2'b01, 2'b00 on six successive rising edges gives `z` = 0, 0, 0, 0, 0, 1 after those edges.
