module path_f7dc3b (
    input [3:0] a,
    input [3:0] b,
    output [3:0] y,
    output sat
);
  wire [4:0] r = {a[3], a} - {b[3], b};
  wire ov = (r[4] ^ r[3]);
  assign y = ov ? (r[4] ? {1'b1, {3{1'b0}}} : {1'b0, {3{1'b1}}}) : r[3:0];
  assign sat = ov;
endmodule
