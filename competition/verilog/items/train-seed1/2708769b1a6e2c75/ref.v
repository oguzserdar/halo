module core_934e52 (
    input [5:0] lhs,
    input [5:0] rhs,
    output lt,
    output le
);
  wire [6:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[6];
  wire w_eq = (lhs == rhs);
  assign lt = w_lt;
  assign le = w_lt | w_eq;
endmodule
