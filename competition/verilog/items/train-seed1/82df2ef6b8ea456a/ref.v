module stage_4bd3e1 (
    input [3:0] x,
    input [3:0] z,
    output [3:0] result,
    output clipped
);
  wire [4:0] r = {x[3], x} + {z[3], z};
  wire ov = (r[4] ^ r[3]);
  assign result = ov ? (r[4] ? {1'b1, {3{1'b0}}} : {1'b0, {3{1'b1}}}) : r[3:0];
  assign clipped = ov;
endmodule
