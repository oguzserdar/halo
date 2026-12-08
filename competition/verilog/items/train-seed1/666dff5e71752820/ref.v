module logic_91a1fa (
    input [3:0] a,
    input [3:0] b,
    output differ,
    output less,
    output less_eq
);
  wire [4:0] w_diff = {a[3], a} - {b[3], b};
  wire w_lt = w_diff[4];
  wire w_eq = (a == b);
  assign differ = !w_eq;
  assign less = w_lt;
  assign less_eq = w_lt | w_eq;
endmodule
