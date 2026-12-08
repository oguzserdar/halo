module stage_ac9143 (
    input [5:0] a,
    input [5:0] b,
    output [5:0] y
);
  wire [6:0] r = {a[5], a} - {b[5], b};
  wire ov = (r[6] ^ r[5]);
  assign y = ov ? (r[6] ? {1'b1, {5{1'b0}}} : {1'b0, {5{1'b1}}}) : r[5:0];
endmodule
