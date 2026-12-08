module engine_8456c5 (
    input [6:0] lhs,
    input [6:0] rhs,
    output [6:0] out
);
  wire [7:0] r = {1'b0, lhs} + {1'b0, rhs};
  wire ov = r[7];
  assign out = ov ? {7{1'b1}} : r[6:0];
endmodule
