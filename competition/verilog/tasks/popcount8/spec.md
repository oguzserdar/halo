Write a synthesizable Verilog module named `popcount8`.

Ports:
- input  [7:0] x
- output [3:0] n

Behaviour (purely combinational): `n` is the number of bits of `x` that are 1, from 0 to 8. Example: x = 8'b1011_0001 gives n = 4.
