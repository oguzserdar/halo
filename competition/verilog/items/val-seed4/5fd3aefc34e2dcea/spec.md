Write a synthesizable Verilog module named `unit_202daa`.

Ports:
- input  [12:0] dividend
- output [3:0]  rem

Behaviour (purely combinational): `dividend` is an unsigned number (0 to 8191). `rem` is the remainder of `dividend` divided by 10. Example: dividend = 13'd1461 gives rem = 1.
