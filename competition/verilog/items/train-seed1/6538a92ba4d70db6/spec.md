Write a synthesizable Verilog module named `block_26bc58`.

Ports:
- input  [7:0]  din
- input  [2:0]  sh
- output [7:0]  dout

No clock; the output follows the inputs. `sh` (unsigned, 0 to 7) selects the amount. `dout` is `din` shifted left by `sh` positions (a logical shift): zeros enter at the low (bit 0) end and bits moved past the other end are lost. Worked example: din = 8'b10111111, sh = 6 -> dout = 8'b11000000.
