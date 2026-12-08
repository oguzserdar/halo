module logic_3057b7 (
    input [4:0] a,
    input [4:0] b,
    output is_ne,
    output is_le
);
  wire [5:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[5];
  wire w_eq = (a == b);
  assign is_ne = !w_eq;
  assign is_le = w_lt | w_eq;
endmodule
