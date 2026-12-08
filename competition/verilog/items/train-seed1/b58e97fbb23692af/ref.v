module stage_27eb1b (
    input [6:0] x,
    input [6:0] z,
    output [6:0] result
);
  wire [7:0] r = {1'b0, x} - {1'b0, z};
  wire ov = r[7];
  assign result = ov ? 7'd0 : r[6:0];
endmodule
