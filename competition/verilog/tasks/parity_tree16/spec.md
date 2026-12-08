Write a synthesizable Verilog module named `parity_tree16`.

Ports:
- input  [15:0] data
- output        parity
- output [3:0]  nib_par

Behaviour (purely combinational):
- `parity` is the XOR of all 16 bits of `data` (1 when an odd number of bits are 1).
- `nib_par[i]` is the XOR of the four bits data[4*i+3 : 4*i], for i = 0..3. So nib_par[0] covers data[3:0] and nib_par[3] covers data[15:12].
