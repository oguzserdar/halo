Write a synthesizable Verilog module named `stage_2206e6`.

Ports:
- input        clk
- input         rst
- input  [1:0]  a
- output [2:0]  q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b110 | S4 | S0 | S3 | S2 |
| S1 | 3'b000 | S2 | S0 | S1 | S2 |
| S2 | 3'b101 | S2 | S3 | S0 | S2 |
| S3 | 3'b110 | S4 | S0 | S1 | S3 |
| S4 | 3'b111 | S4 | S0 | S2 | S0 |

Example: starting in S0 (just after reset), `a` = 2'b01, 2'b10, 2'b11, 2'b01, 2'b01, 2'b11 on six successive rising edges gives `q` = 3'b110, 3'b110, 3'b110, 3'b110, 3'b110, 3'b101 after those edges.
