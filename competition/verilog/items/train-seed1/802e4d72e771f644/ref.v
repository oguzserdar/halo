module stage_197d9c (
    input [6:0] lhs,
    input [6:0] rhs,
    output less_eq,
    output greater_eq
);
  wire [7:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[7];
  wire w_eq = (lhs == rhs);
  assign less_eq = w_lt | w_eq;
  assign greater_eq = !w_lt;
endmodule
