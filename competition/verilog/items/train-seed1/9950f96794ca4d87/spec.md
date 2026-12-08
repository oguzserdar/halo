Write a synthesizable Verilog module named `logic_a43775`.

Ports:
- input  [6:0]  data
- output [2:0]  count

Behaviour (purely combinational): `count` is the number of bits of `data` that are 0, from 0 to 7. Example: data = 7'b1010100 gives count = 4.
