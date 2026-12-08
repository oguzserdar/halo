Write a synthesizable Verilog module named `path_884a2d`.

Ports:
- input        clk
- input         reset_n
- input  [1:0]  ctl
- output        flags

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `ctl` at the edge), and `flags` always shows the output listed for the state it is in now (no dependence on `ctl`). `reset_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S3 | S4 | S4 | S2 |
| S1 | 1 | S2 | S4 | S2 | S4 |
| S2 | 0 | S0 | S1 | S3 | S3 |
| S3 | 0 | S1 | S0 | S3 | S3 |
| S4 | 1 | S2 | S0 | S4 | S4 |

Example: starting in S0 (just after reset), `ctl` = 2'b00, 2'b11, 2'b11, 2'b11, 2'b11, 2'b10 on six successive rising edges gives `flags` = 0, 0, 0, 0, 0, 0 after those edges.
