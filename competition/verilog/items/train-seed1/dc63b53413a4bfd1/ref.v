module logic_9c26c9 (
    input [5:0] a,
    input [5:0] b,
    output is_eq,
    output is_ne,
    output is_le
);
  wire [6:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[6];
  wire w_eq = (a == b);
  assign is_eq = w_eq;
  assign is_ne = !w_eq;
  assign is_le = w_lt | w_eq;
endmodule
