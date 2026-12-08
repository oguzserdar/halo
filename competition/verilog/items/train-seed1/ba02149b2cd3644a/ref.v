module block_a667dd (
    input [4:0] x,
    input [2:0] s,
    output [4:0] y
);
  wire [2:0] r = (s >= 3'd5) ? s - 3'd5 : s;
  wire [9:0] d = {x, x} << r;
  assign y = d[9:5];
endmodule
