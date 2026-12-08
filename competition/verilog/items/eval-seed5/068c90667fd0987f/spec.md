Write a synthesizable Verilog module named `core_680b03`.

Ports:
- input        clk
- input         reset
- input  [1:0]  ctl
- output [2:0]  flags

Sequential circuit, rising edge of `clk`. It has 6 states; after each edge it is in the state the table gives for (state before the edge, `ctl` at the edge), and `flags` always shows the output listed for the state it is in now (no dependence on `ctl`). `reset` (synchronous, active high) sends it to S0 at the next edge.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b101 | S0 | S2 | S2 | S4 |
| S1 | 3'b001 | S2 | S0 | S2 | S4 |
| S2 | 3'b100 | S1 | S2 | S3 | S2 |
| S3 | 3'b000 | S1 | S1 | S5 | S3 |
| S4 | 3'b110 | S0 | S0 | S5 | S2 |
| S5 | 3'b100 | S4 | S2 | S0 | S5 |

Example: starting in S0 (just after reset), `ctl` = 2'b01, 2'b01, 2'b01, 2'b00, 2'b01, 2'b11 on six successive rising edges gives `flags` = 3'b100, 3'b100, 3'b100, 3'b001, 3'b101, 3'b110 after those edges.
