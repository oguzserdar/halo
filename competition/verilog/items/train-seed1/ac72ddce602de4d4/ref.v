module logic_961661 (
    input [5:0] x,
    input [5:0] y,
    output equal,
    output less_eq,
    output greater_eq
);
  wire [6:0] w_diff = {1'b0, x} - {1'b0, y};
  wire w_lt = w_diff[6];
  wire w_eq = (x == y);
  assign equal = w_eq;
  assign less_eq = w_lt | w_eq;
  assign greater_eq = !w_lt;
endmodule
