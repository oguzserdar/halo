Write a synthesizable Verilog module named `block_c05053`.

Ports:
- input        clk
- input         rst
- input         x
- output        y

Sequential circuit, rising edge of `clk`. It has 6 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 0 | S4 | S3 |
| S1 | 1 | S2 | S0 |
| S2 | 0 | S2 | S2 |
| S3 | 0 | S1 | S5 |
| S4 | 0 | S1 | S1 |
| S5 | 0 | S0 | S0 |

Example: starting in S0 (just after reset), `x` = 0, 0, 0, 1, 0, 0 on six successive rising edges gives `y` = 0, 1, 0, 0, 0, 0 after those edges.
