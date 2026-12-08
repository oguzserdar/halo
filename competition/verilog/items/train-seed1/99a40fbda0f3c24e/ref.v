module logic_4cd6bc (
    input [5:0] p,
    input [5:0] q,
    output less_eq,
    output greater,
    output greater_eq
);
  wire [6:0] w_diff = {p[5], p} - {q[5], q};
  wire w_lt = w_diff[6];
  wire w_eq = (p == q);
  assign less_eq = w_lt | w_eq;
  assign greater = !(w_lt | w_eq);
  assign greater_eq = !w_lt;
endmodule
