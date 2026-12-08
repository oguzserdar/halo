Write a synthesizable Verilog module named `core_be4c64`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  a
- output [2:0]  q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b101 | S2 | S1 | S3 | S2 |
| S1 | 3'b001 | S3 | S2 | S4 | S0 |
| S2 | 3'b101 | S1 | S0 | S3 | S2 |
| S3 | 3'b110 | S5 | S4 | S2 | S2 |
| S4 | 3'b101 | S3 | S4 | S1 | S5 |
| S5 | 3'b011 | S5 | S5 | S4 | S0 |

Example: starting in S0 (just after reset), `a` = 2'b10, 2'b01, 2'b00, 2'b11, 2'b11, 2'b00 on six successive rising edges gives `q` = 3'b110, 3'b101, 3'b110, 3'b101, 3'b101, 3'b001 after those edges.
