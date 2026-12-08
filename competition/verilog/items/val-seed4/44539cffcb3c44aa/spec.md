Write a synthesizable Verilog module named `logic_dad806`.

Ports:
- input  [8:0]  a
- output [3:0]  q

Combinational logic only. `q` is the 4-bit field `a[7:4]`: `q[0]` is `a[4]` and `q[3]` is `a[7]`. Worked example: a = 9'b110000001 gives q = 4'b1000.
