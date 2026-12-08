module path_7dd934 (
    input [5:0] x,
    input [5:0] z,
    output [5:0] result
);
  wire [6:0] r = {1'b0, x} - {1'b0, z};
  wire ov = r[6];
  assign result = ov ? 6'd0 : r[5:0];
endmodule
