Write a synthesizable Verilog module named `logic_f19acd`.

Ports:
- input  [2:0]  a
- output [2:0]  y

Combinational logic only, 3 bits wide (Gray code to binary). `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 2 of `y` equals bit 2 of `a`, and for every i from 1 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[2:i]`). Worked example: a = 3'b010 -> y = 3'b011.
