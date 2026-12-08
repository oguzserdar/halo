Write a synthesizable Verilog module named `core_b71779`.

Ports:
- input        clk
- input         srst
- input         step
- output [7:0]  out

Implement an LFSR of 8 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then advance (`step`). `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 8'd31. An advance happens only on edges where `step` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 7 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 7) is 1, bits 6 and 7 of the shifted value are inverted. Equivalently, next = shifted ^ (8'b11000000 if the old bit 7 is 1, else 0).

Worked example: After a reset `out` = 8'b00011111; three advancing edges then give 8'b00111110, 8'b01111100, 8'b11111000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
