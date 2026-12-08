Write a synthesizable Verilog module named `core_04eee8`.

Ports:
- input  [11:0] din
- output [3:0]  mod

Behaviour (purely combinational): `din` is an unsigned number (0 to 4095). `mod` is the remainder of `din` divided by 14. Example: din = 12'd3032 gives mod = 8.
