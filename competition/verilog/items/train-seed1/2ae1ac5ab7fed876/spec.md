Write a synthesizable Verilog module named `core_79fdb2`.

Ports:
- input        clk
- input         srst
- input         step
- input         set
- input  [5:0]  init
- output [5:0]  out

Implement an LFSR of 6 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then load (`set`), then advance (`step`). `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 6'd50. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). An advance happens only on edges where `step` is 1.

Step rule. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 5 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 1, 3 and 5 of `out`.

Worked example: After a reset `out` = 6'b110010; three advancing edges then give 6'b100100, 6'b001001, 6'b010011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
