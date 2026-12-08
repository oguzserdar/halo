Write a synthesizable Verilog module named `block_4d196f`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [7:0]  q

Implement an LFSR of 8 bits, registered on the rising edge of `clk`, with the current state driven on `q`. Priority on each edge: reset, then advance (`en`). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 8'd73. An advance happens only on edges where `en` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 7 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 7) is 1, bits 2 of the shifted value are inverted. Equivalently, next = shifted ^ (8'b00000100 if the old bit 7 is 1, else 0).

Worked example: After a reset `q` = 8'b01001001; three advancing edges then give 8'b10010010, 8'b00100001, 8'b01000010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
