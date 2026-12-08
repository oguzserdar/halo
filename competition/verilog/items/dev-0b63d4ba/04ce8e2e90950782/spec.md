Write a synthesizable Verilog module named `path_dd7121`.

Ports:
- input  [10:0] din
- output [10:0] dout

Combinational logic only, 11 bits wide (binary to Gray code). `dout` is the reflected binary Gray code of the unsigned binary number `din`: bit 10 of `dout` equals bit 10 of `din`, and for every i from 0 to 9, `dout[i]` = `din[i]` XOR `din[i+1]` (equivalently dout = din ^ (din >> 1)). Worked example: din = 11'b00101001000 -> dout = 11'b00111101100.
