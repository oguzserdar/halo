module path_063cd3 (
    input [13:0] a,
    output [12:0] y,
    output [2:0] m
);
  assign y = ($signed(a) / 14'sd3);
  assign m = ($signed(a) % 14'sd3);
endmodule
