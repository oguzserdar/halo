module unit_c1a757 (
    input [4:0] x,
    input [4:0] z,
    output [4:0] result,
    output clipped
);
  wire [5:0] r = {x[4], x} + {z[4], z};
  wire ov = (r[5] ^ r[4]);
  assign result = ov ? (r[5] ? {1'b1, {4{1'b0}}} : {1'b0, {4{1'b1}}}) : r[4:0];
  assign clipped = ov;
endmodule
