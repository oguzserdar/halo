module block_cf0c99 (
    input [3:0] x,
    input [3:0] y,
    output f_le,
    output f_ge
);
  wire [4:0] w_diff = {x[3], x} - {y[3], y};
  wire w_lt = w_diff[4];
  wire w_eq = (x == y);
  assign f_le = w_lt | w_eq;
  assign f_ge = !w_lt;
endmodule
