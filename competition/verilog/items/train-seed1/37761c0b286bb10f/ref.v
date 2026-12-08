module cell_10351c (
    input [6:0] lhs,
    input [6:0] rhs,
    output [6:0] out
);
  wire [7:0] r = {lhs[6], lhs} + {rhs[6], rhs};
  wire ov = (r[7] ^ r[6]);
  assign out = ov ? (r[7] ? {1'b1, {6{1'b0}}} : {1'b0, {6{1'b1}}}) : r[6:0];
endmodule
