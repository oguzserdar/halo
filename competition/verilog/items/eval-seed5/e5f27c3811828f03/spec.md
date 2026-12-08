Write a synthesizable Verilog module named `stage_b88eb3`.

Ports:
- input        clk
- input         reset
- input  [1:0]  ctl
- output [1:0]  flags

Sequential circuit, rising edge of `clk`. It has 3 states; after each edge it is in the state the table gives for (state before the edge, `ctl` at the edge), and `flags` always shows the output listed for the state it is in now (no dependence on `ctl`). `reset` (synchronous, active high) sends it to S0 at the next edge.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 2'b01 | S2 | S0 | S0 | S1 |
| S1 | 2'b10 | S0 | S0 | S2 | S0 |
| S2 | 2'b00 | S2 | S2 | S2 | S0 |

Example: starting in S0 (just after reset), `ctl` = 2'b01, 2'b10, 2'b10, 2'b10, 2'b00, 2'b11 on six successive rising edges gives `flags` = 2'b01, 2'b01, 2'b01, 2'b01, 2'b00, 2'b01 after those edges.
