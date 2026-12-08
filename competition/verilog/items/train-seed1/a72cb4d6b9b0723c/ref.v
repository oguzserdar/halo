module unit_79b816 (
    input [2:0] a,
    input [2:0] b,
    output is_le,
    output is_ge
);
  wire [3:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[3];
  wire w_eq = (a == b);
  assign is_le = w_lt | w_eq;
  assign is_ge = !w_lt;
endmodule
