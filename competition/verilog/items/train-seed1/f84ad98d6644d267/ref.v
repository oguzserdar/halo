module block_f48031 (
    input [7:0] a,
    input [7:0] b,
    output [7:0] y
);
  wire [8:0] r = {a[7], a} + {b[7], b};
  wire ov = (r[8] ^ r[7]);
  assign y = ov ? (r[8] ? {1'b1, {7{1'b0}}} : {1'b0, {7{1'b1}}}) : r[7:0];
endmodule
