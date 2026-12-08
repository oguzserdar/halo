module logic_0f8aef (
    input [6:0] a,
    input [6:0] b,
    output [6:0] y,
    output sat
);
  wire [7:0] r = {a[6], a} + {b[6], b};
  wire ov = (r[7] ^ r[6]);
  assign y = ov ? (r[7] ? {1'b1, {6{1'b0}}} : {1'b0, {6{1'b1}}}) : r[6:0];
  assign sat = ov;
endmodule
