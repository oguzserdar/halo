module cell_006e08 (
    input [4:0] x,
    input [4:0] y,
    output less_eq,
    output greater,
    output greater_eq
);
  wire [5:0] w_diff = {x[4], x} - {y[4], y};
  wire w_lt = w_diff[5];
  wire w_eq = (x == y);
  assign less_eq = w_lt | w_eq;
  assign greater = !(w_lt | w_eq);
  assign greater_eq = !w_lt;
endmodule
