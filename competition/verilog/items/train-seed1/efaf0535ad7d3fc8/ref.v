module cell_e59bb9 (
    input [4:0] a,
    input [4:0] b,
    output [4:0] y
);
  wire [5:0] r = {a[4], a} + {b[4], b};
  wire ov = (r[5] ^ r[4]);
  assign y = ov ? (r[5] ? {1'b1, {4{1'b0}}} : {1'b0, {4{1'b1}}}) : r[4:0];
endmodule
