module block_f78888 (
    input [7:0] x,
    input [7:0] z,
    output [7:0] result,
    output clipped
);
  wire [8:0] r = {x[7], x} + {z[7], z};
  wire ov = (r[8] ^ r[7]);
  assign result = ov ? (r[8] ? {1'b1, {7{1'b0}}} : {1'b0, {7{1'b1}}}) : r[7:0];
  assign clipped = ov;
endmodule
