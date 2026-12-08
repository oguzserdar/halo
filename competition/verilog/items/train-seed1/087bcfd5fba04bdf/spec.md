Write a synthesizable Verilog module named `unit_edb589`.

Ports:
- input  [3:0]  word
- output [1:0]  count

There is no clock; the outputs follow the input combinationally. Drive `count`, an unsigned number, with the bit index (0 = least significant) of the least significant 1 bit of `word`, from 0 to 3. When `word` is 0 there is no such bit and the result is 0. For instance, when word is 4'b1100, count is 2.
