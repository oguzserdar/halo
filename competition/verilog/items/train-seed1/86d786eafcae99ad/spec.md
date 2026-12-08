Write a synthesizable Verilog module named `core_8c02a3`.

Ports:
- input  [3:0]  a
- output [14:0] q

Convert the unsigned 4-bit number on `a` (0 to 15) to a 15-bit thermometer code on `q`: the number of 1 bits equals the value, and they fill `q` from bit 0 upwards with no gaps. No clock. For instance, a = 3 produces q = 15'b000000000000111.
