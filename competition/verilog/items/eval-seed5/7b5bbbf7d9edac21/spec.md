Write a synthesizable Verilog module named `engine_838698`.

Ports:
- input        clk
- input         rst
- input  [1:0]  a
- output        q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 1 | S1 | S2 | S2 | S4 |
| S1 | 0 | S4 | S4 | S1 | S0 |
| S2 | 1 | S3 | S1 | S0 | S3 |
| S3 | 0 | S3 | S1 | S2 | S0 |
| S4 | 0 | S2 | S4 | S4 | S2 |

Example: starting in S0 (just after reset), `a` = 2'b11, 2'b11, 2'b10, 2'b00, 2'b00, 2'b10 on six successive rising edges gives `q` = 0, 1, 1, 0, 0, 0 after those edges.
