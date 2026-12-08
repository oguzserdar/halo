Write a synthesizable Verilog module named `unit_9638ee`.

Ports:
- input        clk
- input         clr
- input         ce
- output [9:0]  value

Implement an LFSR of 10 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then advance (`ce`). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 10'd619. An advance happens only on edges where `ce` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 9 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 9) is 1, bits 1, 2 and 9 of the shifted value are inverted. Equivalently, next = shifted ^ (10'b1000000110 if the old bit 9 is 1, else 0).

Worked example: After a reset `value` = 10'b1001101011; three advancing edges then give 10'b1011010001, 10'b1110100101, 10'b0101001101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
