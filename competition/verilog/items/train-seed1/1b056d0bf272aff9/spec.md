Write a synthesizable Verilog module named `engine_e4da0b`.

Ports:
- input  [4:0]  data
- input  [2:0]  amt
- output [4:0]  out

Behaviour (purely combinational): `out` is `data` rotated right by `amt` positions (bit (i + amt) mod 5 of `data` becomes bit i of `out`); no bits are lost. Amounts of 5 or more rotate by `amt` - 5. `amt` is an unsigned amount from 0 to 7. Example: data = 5'b11011, amt = 2 gives out = 5'b11110.
