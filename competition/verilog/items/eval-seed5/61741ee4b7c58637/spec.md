Write a synthesizable Verilog module named `logic_bf1806`.

Ports:
- input        clk
- input         clr_n
- input         sel
- output [2:0]  z

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 3'b010 | S4 | S0 |
| S1 | 3'b111 | S4 | S3 |
| S2 | 3'b111 | S0 | S1 |
| S3 | 3'b100 | S2 | S4 |
| S4 | 3'b101 | S2 | S3 |

Example: starting in S0 (just after reset), `sel` = 1, 0, 1, 1, 0, 0 on six successive rising edges gives `z` = 3'b010, 3'b101, 3'b100, 3'b101, 3'b111, 3'b010 after those edges.
