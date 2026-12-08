module logic_ae155f (
    input [12:0] din,
    output [11:0] div
);
  assign div = ($signed(din) / 13'sd3);
endmodule
