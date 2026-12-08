module logic_f19acd (
    input [2:0] a,
    output [2:0] y
);
  assign y = {
    (^a[2:2]),
    (^a[2:1]),
    (^a[2:0])
  };
endmodule
