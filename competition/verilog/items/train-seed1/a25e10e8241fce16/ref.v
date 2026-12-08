module cell_a1b88b (
    input [2:0] lhs,
    input [2:0] rhs,
    output f_ne,
    output f_lt,
    output f_ge
);
  wire [3:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[3];
  wire w_eq = (lhs == rhs);
  assign f_ne = !w_eq;
  assign f_lt = w_lt;
  assign f_ge = !w_lt;
endmodule
