module core_966259 (
    input [5:0] lhs,
    input [5:0] rhs,
    output [5:0] out,
    output ovf
);
  wire [6:0] r = {1'b0, lhs} - {1'b0, rhs};
  wire ov = r[6];
  assign out = ov ? 6'd0 : r[5:0];
  assign ovf = ov;
endmodule
