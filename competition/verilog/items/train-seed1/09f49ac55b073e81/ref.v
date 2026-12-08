module cell_d067a8 (
    input [7:0] lhs,
    input [7:0] rhs,
    output f_lt,
    output f_ge
);
  wire [8:0] w_diff = {lhs[7], lhs} - {rhs[7], rhs};
  wire w_lt = w_diff[8];
  wire w_eq = (lhs == rhs);
  assign f_lt = w_lt;
  assign f_ge = !w_lt;
endmodule
