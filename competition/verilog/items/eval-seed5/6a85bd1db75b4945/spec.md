Write a synthesizable Verilog module named `block_5baeb9`.

Ports:
- input        clk
- input         clr_n
- input  [1:0]  sel
- output [1:0]  z

Sequential circuit, rising edge of `clk`. It has 6 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 2'b10 | S3 | S3 | S3 | S4 |
| S1 | 2'b11 | S3 | S4 | S4 | S2 |
| S2 | 2'b10 | S1 | S0 | S2 | S0 |
| S3 | 2'b01 | S4 | S1 | S4 | S3 |
| S4 | 2'b00 | S5 | S4 | S1 | S5 |
| S5 | 2'b00 | S5 | S0 | S2 | S1 |

Example: starting in S0 (just after reset), `sel` = 2'b01, 2'b11, 2'b01, 2'b00, 2'b00, 2'b11 on six successive rising edges gives `z` = 2'b01, 2'b01, 2'b11, 2'b01, 2'b00, 2'b00 after those edges.
