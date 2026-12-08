Write a synthesizable Verilog module named `engine_985e37`.

Ports:
- input        clk
- input         rst
- input  [1:0]  x
- output [2:0]  y

Sequential circuit, rising edge of `clk`. It has 4 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b011 | S2 | S1 | S0 | S2 |
| S1 | 3'b110 | S0 | S2 | S0 | S1 |
| S2 | 3'b100 | S1 | S3 | S0 | S3 |
| S3 | 3'b000 | S3 | S1 | S2 | S0 |

Example: starting in S0 (just after reset), `x` = 2'b01, 2'b01, 2'b01, 2'b00, 2'b00, 2'b01 on six successive rising edges gives `y` = 3'b110, 3'b100, 3'b000, 3'b000, 3'b000, 3'b110 after those edges.
