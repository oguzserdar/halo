Write a synthesizable Verilog module named `engine_73065f`.

Ports:
- input        clk
- input         reset
- input  [1:0]  ctl
- output        flags

Sequential circuit, rising edge of `clk`. It has 6 states; after each edge it is in the state the table gives for (state before the edge, `ctl` at the edge), and `flags` always shows the output listed for the state it is in now (no dependence on `ctl`). `reset` (synchronous, active high) sends it to S0 at the next edge.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S0 | S0 | S2 | S1 |
| S1 | 0 | S4 | S1 | S1 | S0 |
| S2 | 1 | S2 | S3 | S3 | S4 |
| S3 | 0 | S5 | S4 | S4 | S0 |
| S4 | 1 | S3 | S4 | S5 | S2 |
| S5 | 0 | S0 | S1 | S3 | S0 |

Example: starting in S0 (just after reset), `ctl` = 2'b10, 2'b10, 2'b10, 2'b10, 2'b01, 2'b00 on six successive rising edges gives `flags` = 1, 0, 1, 0, 0, 1 after those edges.
