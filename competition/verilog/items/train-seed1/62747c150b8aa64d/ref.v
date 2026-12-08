module engine_fe5950 (
    input [3:0] p,
    input [3:0] q,
    output f_eq,
    output f_ge
);
  wire [4:0] w_diff = {p[3], p} - {q[3], q};
  wire w_lt = w_diff[4];
  wire w_eq = (p == q);
  assign f_eq = w_eq;
  assign f_ge = !w_lt;
endmodule
