module stage_c63b8f (
    input [7:0] lhs,
    input [7:0] rhs,
    output [7:0] out,
    output ovf
);
  wire [8:0] r = {lhs[7], lhs} - {rhs[7], rhs};
  wire ov = (r[8] ^ r[7]);
  assign out = ov ? (r[8] ? {1'b1, {7{1'b0}}} : {1'b0, {7{1'b1}}}) : r[7:0];
  assign ovf = ov;
endmodule
