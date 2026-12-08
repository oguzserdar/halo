Write a synthesizable Verilog module named `block_db480c`.

Ports:
- input  [6:0]  din
- input  [2:0]  sh
- output [6:0]  dout

No clock; the output follows the inputs. `sh` (unsigned, 0 to 7) selects the amount. `dout` is `din` rotated right by `sh` positions (bit (i + sh) mod 7 of `din` becomes bit i of `dout`); no bits are lost. Amounts of 7 or more rotate by `sh` - 7. Worked example: din = 7'b1010001, sh = 3 -> dout = 7'b0011010.
