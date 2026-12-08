module cell_11c077 (
    input [5:0] x,
    input [5:0] z,
    output [5:0] result,
    output clipped
);
  wire [6:0] r = {1'b0, x} + {1'b0, z};
  wire ov = r[6];
  assign result = ov ? {6{1'b1}} : r[5:0];
  assign clipped = ov;
endmodule
