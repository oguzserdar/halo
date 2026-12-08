module stage_ef39f0 (
    input [2:0] lhs,
    input [2:0] rhs,
    output is_ne,
    output is_lt
);
  wire [3:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[3];
  wire w_eq = (lhs == rhs);
  assign is_ne = !w_eq;
  assign is_lt = w_lt;
endmodule
