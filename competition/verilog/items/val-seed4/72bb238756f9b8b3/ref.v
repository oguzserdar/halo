module cell_518ff6 (
    input [6:0] din,
    output [4:0] div
);
  assign div = ($signed(din) / 7'sd6);
endmodule
