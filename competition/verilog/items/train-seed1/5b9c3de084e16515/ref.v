module block_2a7bc9 (
    input [5:0] p,
    input [5:0] q,
    output ne,
    output le,
    output gt
);
  wire [6:0] w_diff = {1'b0, p} - {1'b0, q};
  wire w_lt = w_diff[6];
  wire w_eq = (p == q);
  assign ne = !w_eq;
  assign le = w_lt | w_eq;
  assign gt = !(w_lt | w_eq);
endmodule
