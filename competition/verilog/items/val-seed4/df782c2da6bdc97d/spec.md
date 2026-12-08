Write a synthesizable Verilog module named `cell_231125`.

Ports:
- input  [15:0] a
- output [8:0]  q

There is no clock; the output follows the inputs combinationally. `q` is the 9-bit field `a[10:2]`: `q[0]` is `a[2]` and `q[8]` is `a[10]`. For instance, a = 16'b0101100000101110 gives q = 9'b000001011.
