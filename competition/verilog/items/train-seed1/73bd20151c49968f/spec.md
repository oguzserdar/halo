Write a synthesizable Verilog module named `stage_145551`.

Ports:
- input  [1:0]  code
- output [2:0]  level

Combinational logic only. For each i from 0 to 2, drive `level`[i] = 1 if the unsigned value of `code` is greater than i, else 0 (so code = 0 gives all zeros and code = 3 gives all ones). Worked example: code = 1 -> level = 3'b001.
