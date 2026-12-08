Write a synthesizable Verilog module named `logic_8aa87e`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [3:0]  q

Implement an LFSR of 4 bits, registered on the rising edge of `clk`, with the current state driven on `q`. Priority on each edge: reset, then advance (`en`). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 4'd5. An advance happens only on edges where `en` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 3 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 3) is 1, bits 2 of the shifted value are inverted. Equivalently, next = shifted ^ (4'b0100 if the old bit 3 is 1, else 0).

Worked example: After a reset `q` = 4'b0101; three advancing edges then give 4'b1010, 4'b0001, 4'b0010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
