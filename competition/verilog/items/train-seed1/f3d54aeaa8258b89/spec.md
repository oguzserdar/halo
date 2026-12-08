Write a synthesizable Verilog module named `cell_41ca3e`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [4:0]  q

Implement an LFSR of 5 bits, registered on the rising edge of `clk`, with the current state driven on `q`. Priority on each edge: reset, then advance (`en`). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 5'd24. An advance happens only on edges where `en` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 4 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 4) is 1, bits 4 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b10000 if the old bit 4 is 1, else 0).

Worked example: After a reset `q` = 5'b11000; three advancing edges then give 5'b00001, 5'b00010, 5'b00100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
