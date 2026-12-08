Write a synthesizable Verilog module named `logic_6ca952`.

Ports:
- input        clk
- input         rst
- input         a
- output [2:0]  q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 3'b110 | S1 | S0 |
| S1 | 3'b110 | S2 | S2 |
| S2 | 3'b101 | S1 | S4 |
| S3 | 3'b000 | S2 | S4 |
| S4 | 3'b000 | S3 | S0 |

Example: starting in S0 (just after reset), `a` = 1, 1, 0, 0, 1, 1 on six successive rising edges gives `q` = 3'b110, 3'b110, 3'b110, 3'b101, 3'b000, 3'b110 after those edges.
