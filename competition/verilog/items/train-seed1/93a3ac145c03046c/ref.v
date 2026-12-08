module unit_f0f0ee (
    input [4:0] p,
    input [4:0] q,
    output f_lt,
    output f_ge
);
  wire [5:0] w_diff = {1'b0, p} - {1'b0, q};
  wire w_lt = w_diff[5];
  wire w_eq = (p == q);
  assign f_lt = w_lt;
  assign f_ge = !w_lt;
endmodule
