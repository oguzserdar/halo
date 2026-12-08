module sat_add_u8 (
  input  [7:0] a,
  input  [7:0] b,
  output [7:0] s,
  output ovf
);
  wire [8:0] sum = {1'b0, a} + {1'b0, b};
  assign ovf = sum[8];
  assign s = sum[8] ? 8'hFF : sum[7:0];
endmodule
