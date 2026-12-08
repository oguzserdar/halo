Write a synthesizable Verilog module named `unit_b8491a`.

Ports:
- input        clk
- input         rst
- input         x
- output [2:0]  y

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 3'b000 | S1 | S0 |
| S1 | 3'b001 | S4 | S3 |
| S2 | 3'b001 | S4 | S1 |
| S3 | 3'b011 | S4 | S3 |
| S4 | 3'b101 | S4 | S2 |

Example: starting in S0 (just after reset), `x` = 0, 0, 1, 0, 1, 0 on six successive rising edges gives `y` = 3'b001, 3'b101, 3'b001, 3'b101, 3'b001, 3'b101 after those edges.
