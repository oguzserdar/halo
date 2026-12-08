module unit_981030 (
    input [4:0] x,
    input [4:0] z,
    output [4:0] result,
    output clipped
);
  wire [5:0] r = {1'b0, x} + {1'b0, z};
  wire ov = r[5];
  assign result = ov ? {5{1'b1}} : r[4:0];
  assign clipped = ov;
endmodule
