Write a synthesizable Verilog module named `gray_decode6`.

Ports:
- input  [5:0] gray
- output [5:0] bin

Behaviour (purely combinational): `bin` is the binary value whose reflected binary Gray code is `gray`: bin[5] = gray[5], and bin[i] = bin[i+1] ^ gray[i] for i = 4 down to 0. Example: gray = 6'b000011 gives bin = 6'd2.
