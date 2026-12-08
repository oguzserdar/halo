Write a synthesizable Verilog module named `unit_f0f0ee`.

Ports:
- input  [4:0]  p
- input  [4:0]  q
- output        f_lt
- output        f_ge

Both inputs are 5-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `f_lt` is 1 exactly when p is less than q. `f_ge` is 1 exactly when p is greater than or equal to q. For instance, p = 5'b01011 (11) and q = 5'b10100 (20) produce f_lt = 1, f_ge = 0.
