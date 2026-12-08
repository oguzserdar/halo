module engine_0a9952 (
    input [4:0] a,
    input [4:0] b,
    output is_eq,
    output is_ne,
    output is_le
);
  wire [5:0] w_diff = {a[4], a} - {b[4], b};
  wire w_lt = w_diff[5];
  wire w_eq = (a == b);
  assign is_eq = w_eq;
  assign is_ne = !w_eq;
  assign is_le = w_lt | w_eq;
endmodule
