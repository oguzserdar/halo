module cell_29c0ea (
    input [13:0] din,
    output [10:0] div
);
  assign div = ($signed(din) / 14'sd9);
endmodule
