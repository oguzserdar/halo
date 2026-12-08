module logic_d17907 (
    input [14:0] din,
    output [14:0] dout
);
  assign dout = {{13{din[10]}}, din[10:9]};
endmodule
