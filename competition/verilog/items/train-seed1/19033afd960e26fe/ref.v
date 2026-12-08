module engine_8bea2f (
    input [3:0] a,
    input [3:0] b,
    output is_eq,
    output is_ne,
    output is_le
);
  wire [4:0] w_diff = {a[3], a} - {b[3], b};
  wire w_lt = w_diff[4];
  wire w_eq = (a == b);
  assign is_eq = w_eq;
  assign is_ne = !w_eq;
  assign is_le = w_lt | w_eq;
endmodule
