module core_284f3b (
    input [5:0] x,
    input [5:0] z,
    output [5:0] result,
    output clipped
);
  wire [6:0] r = {x[5], x} + {z[5], z};
  wire ov = (r[6] ^ r[5]);
  assign result = ov ? (r[6] ? {1'b1, {5{1'b0}}} : {1'b0, {5{1'b1}}}) : r[5:0];
  assign clipped = ov;
endmodule
