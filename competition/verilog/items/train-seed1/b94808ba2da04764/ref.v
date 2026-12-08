module logic_129a10 (
    input [5:0] x,
    input [5:0] y,
    output f_eq,
    output f_gt,
    output f_ge
);
  wire [6:0] w_diff = {1'b0, x} - {1'b0, y};
  wire w_lt = w_diff[6];
  wire w_eq = (x == y);
  assign f_eq = w_eq;
  assign f_gt = !(w_lt | w_eq);
  assign f_ge = !w_lt;
endmodule
