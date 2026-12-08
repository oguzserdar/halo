Write a synthesizable Verilog module named `logic_14260a`.

Ports:
- input  [12:0] din
- output [12:0] dout

Combinational logic only, 13 bits wide (binary to Gray code). `dout` is the reflected binary Gray code of the unsigned binary number `din`: bit 12 of `dout` equals bit 12 of `din`, and for every i from 0 to 11, `dout[i]` = `din[i]` XOR `din[i+1]` (equivalently dout = din ^ (din >> 1)). Worked example: din = 13'b1110011110100 -> dout = 13'b1001010001110.
