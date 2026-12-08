module stage_b04141 (
    input [5:0] lhs,
    input [5:0] rhs,
    output [5:0] out
);
  wire [6:0] r = {lhs[5], lhs} + {rhs[5], rhs};
  wire ov = (r[6] ^ r[5]);
  assign out = ov ? (r[6] ? {1'b1, {5{1'b0}}} : {1'b0, {5{1'b1}}}) : r[5:0];
endmodule
