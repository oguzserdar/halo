Write a synthesizable Verilog module named `block_82abf6`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [5:0]  q

Implement an LFSR of 6 bits, registered on the rising edge of `clk`, with the current state driven on `q`. Priority on each edge: reset, then advance (`en`). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 6'd13. An advance happens only on edges where `en` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 5 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 5) is 1, bits 3 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b001000 if the old bit 5 is 1, else 0).

Worked example: After a reset `q` = 6'b001101; three advancing edges then give 6'b011010, 6'b110100, 6'b100001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
