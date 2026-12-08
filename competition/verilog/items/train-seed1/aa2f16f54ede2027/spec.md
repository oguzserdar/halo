Write a synthesizable Verilog module named `engine_f2ac27`.

Ports:
- input        clk
- input         rst
- input         en
- input         load
- input  [9:0]  din
- output [9:0]  q

Implement an LFSR of 10 bits, registered on the rising edge of `clk`, with the current state driven on `q`. Priority on each edge: reset, then load (`load`), then advance (`en`). `rst` is a synchronous reset, active high: on an edge where it is active, `q` becomes 10'd449. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). An advance happens only on edges where `en` is 1.

Step rule. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 9 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 5 and 7 of `q`.

Worked example: After a reset `q` = 10'b0111000001; three advancing edges then give 10'b0011100000, 10'b0001110000, 10'b1000111000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
