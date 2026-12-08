module core_adc905 (
    input [11:0] din,
    output [8:0] div,
    output [4:0] mod
);
  assign div = ($signed(din) / 12'sd12);
  assign mod = ($signed(din) % 12'sd12);
endmodule
