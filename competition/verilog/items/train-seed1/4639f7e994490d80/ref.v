module engine_d563d5 (
    input [6:0] x,
    input [6:0] z,
    output [6:0] result,
    output clipped
);
  wire [7:0] r = {1'b0, x} + {1'b0, z};
  wire ov = r[7];
  assign result = ov ? {7{1'b1}} : r[6:0];
  assign clipped = ov;
endmodule
