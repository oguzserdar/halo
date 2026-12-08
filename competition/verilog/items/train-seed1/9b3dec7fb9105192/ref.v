module block_974737 (
    input [5:0] p,
    input [5:0] q,
    output f_ne,
    output f_le
);
  wire [6:0] w_diff = {p[5], p} - {q[5], q};
  wire w_lt = w_diff[6];
  wire w_eq = (p == q);
  assign f_ne = !w_eq;
  assign f_le = w_lt | w_eq;
endmodule
