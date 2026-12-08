module engine_c5f94f (
    input [7:0] x,
    input [7:0] y,
    output differ,
    output less,
    output greater
);
  wire [8:0] w_diff = {x[7], x} - {y[7], y};
  wire w_lt = w_diff[8];
  wire w_eq = (x == y);
  assign differ = !w_eq;
  assign less = w_lt;
  assign greater = !(w_lt | w_eq);
endmodule
