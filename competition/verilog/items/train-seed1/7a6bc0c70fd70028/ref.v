module block_cba531 (
    input [6:0] x,
    input [6:0] z,
    output [6:0] result,
    output clipped
);
  wire [7:0] r = {x[6], x} - {z[6], z};
  wire ov = (r[7] ^ r[6]);
  assign result = ov ? (r[7] ? {1'b1, {6{1'b0}}} : {1'b0, {6{1'b1}}}) : r[6:0];
  assign clipped = ov;
endmodule
