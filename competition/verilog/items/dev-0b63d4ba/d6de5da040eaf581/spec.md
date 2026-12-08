Write a synthesizable Verilog module named `engine_ad9588`.

Ports:
- input        clk
- input         rst_n
- input         a
- output [2:0]  q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 3'b111 | S2 | S2 |
| S1 | 3'b110 | S0 | S0 |
| S2 | 3'b100 | S2 | S1 |

Example: starting in S0 (just after reset), `a` = 0, 0, 1, 0, 1, 0 on six successive rising edges gives `q` = 3'b100, 3'b100, 3'b110, 3'b111, 3'b100, 3'b100 after those edges.
