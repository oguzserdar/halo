module logic_0188f7 (
    input [6:0] x,
    output [4:0] r
);
  assign r = ($signed(x) % 7'sd12);
endmodule
