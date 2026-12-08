Write a synthesizable Verilog module named `block_c0fd4b`.

Ports:
- input  [12:0] a
- input  [9:0]  b
- output [12:0] q

There is no clock; the output follows the inputs combinationally. `q` equals `a` except in bits 11 down to 2, which hold `b` instead (`q[2]` is `b[0]`, `q[11]` is `b[9]`); every other bit of `q` is the same bit of `a`. For instance, a = 13'b0100010100001, b = 10'b1001011011 gives q = 13'b0100101101101.
