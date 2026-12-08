module engine_d6a69c (
    input [3:0] p,
    input [3:0] q,
    output differ,
    output less
);
  wire [4:0] w_diff = {1'b0, p} - {1'b0, q};
  wire w_lt = w_diff[4];
  wire w_eq = (p == q);
  assign differ = !w_eq;
  assign less = w_lt;
endmodule
