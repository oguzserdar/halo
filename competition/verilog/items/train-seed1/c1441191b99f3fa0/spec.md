Write a synthesizable Verilog module named `logic_08d46c`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         load
- input  [6:0]  din
- output [6:0]  q

Implement an LFSR of 7 bits, registered on the rising edge of `clk`, with the current state driven on `q`. Priority on each edge: reset, then load (`load`), then advance (`en`). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 7'd68. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). An advance happens only on edges where `en` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 6 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 6) is 1, bits 2 and 5 of the shifted value are inverted. Equivalently, next = shifted ^ (7'b0100100 if the old bit 6 is 1, else 0).

Worked example: After a reset `q` = 7'b1000100; three advancing edges then give 7'b0101101, 7'b1011010, 7'b0010001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
