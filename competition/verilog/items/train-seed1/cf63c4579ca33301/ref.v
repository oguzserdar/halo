module logic_6e2e84 (
    input [7:0] lhs,
    input [7:0] rhs,
    output [7:0] out,
    output ovf
);
  wire [8:0] r = {1'b0, lhs} + {1'b0, rhs};
  wire ov = r[8];
  assign out = ov ? {8{1'b1}} : r[7:0];
  assign ovf = ov;
endmodule
