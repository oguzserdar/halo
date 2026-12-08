Write a synthesizable Verilog module named `engine_a700c5`.

Ports:
- input        clk
- input         reset_n
- input         enable
- input         ld
- input  [4:0]  data
- output [4:0]  state

Implement an LFSR of 5 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then load (`ld`), then advance (`enable`). `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 5'd10. Else, when `ld` is 1, `state` is loaded with `data` (regardless of `enable`). An advance happens only on edges where `enable` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 4 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 4) is 1, bits 3 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b01000 if the old bit 4 is 1, else 0).

Worked example: After a reset `state` = 5'b01010; three advancing edges then give 5'b10100, 5'b00001, 5'b00010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
