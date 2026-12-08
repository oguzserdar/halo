module unit_a0830f (
    input [3:0] lhs,
    input [3:0] rhs,
    output [3:0] out,
    output ovf
);
  wire [4:0] r = {1'b0, lhs} + {1'b0, rhs};
  wire ov = r[4];
  assign out = ov ? {4{1'b1}} : r[3:0];
  assign ovf = ov;
endmodule
