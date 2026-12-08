Write a synthesizable Verilog module named `engine_fdc52f`.

Ports:
- input        clk
- input         srst
- input         step
- input         set
- input  [8:0]  init
- output [8:0]  out

Implement an LFSR of 9 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then load (`set`), then advance (`step`). `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 9'd33. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). An advance happens only on edges where `step` is 1.

Step rule. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 8; in addition, when that outgoing bit (the old bit 0) is 1, bits 4 and 6 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b001010000 if the old bit 0 is 1, else 0).

Worked example: After a reset `out` = 9'b000100001; three advancing edges then give 9'b101000000, 9'b010100000, 9'b001010000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
