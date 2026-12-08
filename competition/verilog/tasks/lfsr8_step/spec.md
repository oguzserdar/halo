Write a synthesizable Verilog module named `lfsr8_step`, an 8-bit Fibonacci LFSR.

Ports:
- input        clk
- input        rst
- input        load
- input        en
- input  [7:0] seed
- output [7:0] q

Behaviour (q is a register updated on the rising edge of `clk`, with this priority):
1. rst = 1 (synchronous, active high): q <= 8'h01.
2. else load = 1: q <= seed.
3. else en = 1: q shifts left by one and the new bit 0 is the feedback q[7] ^ q[5] ^ q[4] ^ q[3] (taken from q before the edge). That is, q <= {q[6:0], q[7]^q[5]^q[4]^q[3]}.
4. else q holds.
