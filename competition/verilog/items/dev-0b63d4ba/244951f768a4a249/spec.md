Write a synthesizable Verilog module named `core_54ab29`.

Ports:
- input        clk
- input         rst
- input         x
- output        y

Sequential circuit, rising edge of `clk`. It has 4 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 0 | S1 | S2 |
| S1 | 1 | S3 | S1 |
| S2 | 1 | S0 | S0 |
| S3 | 0 | S0 | S2 |

Example: starting in S0 (just after reset), `x` = 1, 1, 0, 1, 1, 0 on six successive rising edges gives `y` = 1, 0, 1, 1, 1, 0 after those edges.
