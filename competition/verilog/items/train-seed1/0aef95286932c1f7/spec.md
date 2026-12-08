Write a synthesizable Verilog module named `unit_0a33d7`.

Ports:
- input        clk
- input         reset
- input         enable
- input         ld
- input  [9:0]  data
- output [9:0]  state

Implement an LFSR of 10 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then load (`ld`), then advance (`enable`). `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 10'd730. Else, when `ld` is 1, `state` is loaded with `data` (regardless of `enable`). An advance happens only on edges where `enable` is 1.

Step rule. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 9; in addition, when that outgoing bit (the old bit 0) is 1, bits 0 and 3 of the shifted value are inverted. Equivalently, next = shifted ^ (10'b0000001001 if the old bit 0 is 1, else 0).

Worked example: After a reset `state` = 10'b1011011010; three advancing edges then give 10'b0101101101, 10'b1010111111, 10'b1101010110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
