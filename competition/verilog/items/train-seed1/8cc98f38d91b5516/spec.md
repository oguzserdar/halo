Write a synthesizable Verilog module named `cell_d4f575`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [8:0]  q

Implement an LFSR of 9 bits, registered on the rising edge of `clk`, with the current state driven on `q`. Priority on each edge: reset, then advance (`en`). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 9'd15. An advance happens only on edges where `en` is 1.

Step rule. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 8; in addition, when that outgoing bit (the old bit 0) is 1, bits 2 and 3 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b000001100 if the old bit 0 is 1, else 0).

Worked example: After a reset `q` = 9'b000001111; three advancing edges then give 9'b100001011, 9'b110001001, 9'b111001000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
