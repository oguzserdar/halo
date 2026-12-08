module logic_9559eb (
    input [5:0] lhs,
    input [5:0] rhs,
    output f_eq,
    output f_gt
);
  wire [6:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[6];
  wire w_eq = (lhs == rhs);
  assign f_eq = w_eq;
  assign f_gt = !(w_lt | w_eq);
endmodule
