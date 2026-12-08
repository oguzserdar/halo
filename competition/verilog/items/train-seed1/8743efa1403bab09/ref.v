module block_618f8f (
    input [3:0] p,
    input [3:0] q,
    output f_ne,
    output f_lt,
    output f_ge
);
  wire [4:0] w_diff = {p[3], p} - {q[3], q};
  wire w_lt = w_diff[4];
  wire w_eq = (p == q);
  assign f_ne = !w_eq;
  assign f_lt = w_lt;
  assign f_ge = !w_lt;
endmodule
