Write a synthesizable Verilog module named `block_74b296`.

Ports:
- input        clk
- input         reset
- input         ctl
- output        flags

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `ctl` at the edge), and `flags` always shows the output listed for the state it is in now (no dependence on `ctl`). `reset` (synchronous, active high) sends it to S0 at the next edge.

| state | `flags` | next if `ctl` = 0 | next if `ctl` = 1 |
|---|---|---|---|
| S0 | 1 | S0 | S4 |
| S1 | 1 | S3 | S2 |
| S2 | 1 | S1 | S1 |
| S3 | 0 | S3 | S1 |
| S4 | 0 | S3 | S0 |

Example: starting in S0 (just after reset), `ctl` = 1, 0, 0, 1, 0, 0 on six successive rising edges gives `flags` = 0, 0, 0, 1, 0, 0 after those edges.
