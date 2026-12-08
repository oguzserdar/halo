module core_139232 (
    input [4:0] lhs,
    input [4:0] rhs,
    output [4:0] out
);
  wire [5:0] r = {1'b0, lhs} - {1'b0, rhs};
  wire ov = r[5];
  assign out = ov ? 5'd0 : r[4:0];
endmodule
