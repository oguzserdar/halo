Write a synthesizable Verilog module named `bcd_increment2`.

Ports:
- input  [7:0] bcd
- output [7:0] next
- output       carry

Behaviour (purely combinational):
- `bcd` holds a two-digit packed BCD number: bcd[7:4] is the tens digit and bcd[3:0] the units digit, each 0..9. Inputs are always valid BCD.
- `next` is bcd + 1 in the same packed BCD form, wrapping from 99 to 00. Examples: 8'h09 -> 8'h10, 8'h45 -> 8'h46, 8'h99 -> 8'h00.
- `carry` is 1 only when the input is 99 (the wrap case), otherwise 0.
