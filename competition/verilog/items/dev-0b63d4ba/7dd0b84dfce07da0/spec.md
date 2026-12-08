Write a synthesizable Verilog module named `core_279fde`.

Ports:
- input  [20:0] din
- output [20:0] dout

Combinational logic only, 21 bits wide (binary to Gray code). `dout` is the reflected binary Gray code of the unsigned binary number `din`: bit 20 of `dout` equals bit 20 of `din`, and for every i from 0 to 19, `dout[i]` = `din[i]` XOR `din[i+1]` (equivalently dout = din ^ (din >> 1)). Worked example: din = 21'b101110101011111100101 -> dout = 21'b111001111110000010111.
