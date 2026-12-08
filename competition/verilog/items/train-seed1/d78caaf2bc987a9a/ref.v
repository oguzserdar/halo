module block_e11d23 (
    input [5:0] lhs,
    input [5:0] rhs,
    output is_ne,
    output is_lt,
    output is_le
);
  wire [6:0] w_diff = {lhs[5], lhs} - {rhs[5], rhs};
  wire w_lt = w_diff[6];
  wire w_eq = (lhs == rhs);
  assign is_ne = !w_eq;
  assign is_lt = w_lt;
  assign is_le = w_lt | w_eq;
endmodule
