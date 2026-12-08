Write a synthesizable Verilog module named `path_3ac040`.

Ports:
- input  [11:0] din
- output [11:0] dout

Combinational logic only, 12 bits wide (binary to Gray code). `dout` is the reflected binary Gray code of the unsigned binary number `din`: bit 11 of `dout` equals bit 11 of `din`, and for every i from 0 to 10, `dout[i]` = `din[i]` XOR `din[i+1]` (equivalently dout = din ^ (din >> 1)). Worked example: din = 12'b111100010000 -> dout = 12'b100010011000.
