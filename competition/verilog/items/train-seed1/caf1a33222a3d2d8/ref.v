module path_852244 (
    input [3:0] x,
    input [3:0] z,
    output [3:0] result,
    output clipped
);
  wire [4:0] r = {1'b0, x} - {1'b0, z};
  wire ov = r[4];
  assign result = ov ? 4'd0 : r[3:0];
  assign clipped = ov;
endmodule
