module cell_8d01b0 (
    input [3:0] a,
    input [3:0] b,
    output is_ne,
    output is_ge
);
  wire [4:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[4];
  wire w_eq = (a == b);
  assign is_ne = !w_eq;
  assign is_ge = !w_lt;
endmodule
