module logic_46b503 (
    input [9:0] x,
    input [1:0] v,
    output [9:0] y
);
  assign y = {x[9:9], v[1:0], x[6:0]};
endmodule
