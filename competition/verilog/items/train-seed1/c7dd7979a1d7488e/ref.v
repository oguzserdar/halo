module engine_e51928 (
    input [7:0] a,
    input [7:0] b,
    output [7:0] y
);
  wire [8:0] r = {1'b0, a} - {1'b0, b};
  wire ov = r[8];
  assign y = ov ? 8'd0 : r[7:0];
endmodule
