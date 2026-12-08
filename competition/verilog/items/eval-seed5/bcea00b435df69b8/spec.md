Write a synthesizable Verilog module named `path_7e0335`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  a
- output [2:0]  q

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `a` at the edge), and `q` always shows the output listed for the state it is in now (no dependence on `a`). `rst_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b000 | S2 | S2 | S4 | S4 |
| S1 | 3'b100 | S3 | S4 | S4 | S0 |
| S2 | 3'b000 | S1 | S2 | S0 | S3 |
| S3 | 3'b001 | S0 | S4 | S1 | S3 |
| S4 | 3'b110 | S1 | S3 | S1 | S1 |

Example: starting in S0 (just after reset), `a` = 2'b11, 2'b00, 2'b00, 2'b00, 2'b10, 2'b00 on six successive rising edges gives `q` = 3'b110, 3'b100, 3'b001, 3'b000, 3'b110, 3'b100 after those edges.
