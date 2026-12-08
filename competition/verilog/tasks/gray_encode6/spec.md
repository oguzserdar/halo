Write a synthesizable Verilog module named `gray_encode6`.

Ports:
- input  [5:0] bin
- output [5:0] gray

Behaviour (purely combinational): `gray` is the reflected binary Gray code of `bin`: gray[5] = bin[5], and gray[i] = bin[i+1] ^ bin[i] for i = 0..4. Example: bin = 6'd2 (000010) gives gray = 000011.
