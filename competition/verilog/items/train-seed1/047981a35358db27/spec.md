Write a synthesizable Verilog module named `path_c65e34`.

Ports:
- input  [5:0]  a
- input  [5:0]  b
- output        ne
- output        lt
- output        ge

Both inputs are 6-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `ne` is 1 exactly when a is not equal to b. `lt` is 1 exactly when a is less than b. `ge` is 1 exactly when a is greater than or equal to b. For instance, a = 6'b001100 (12) and b = 6'b110011 (51) produce ne = 1, lt = 1, ge = 0.
