module stage_1f6753 (
    input [13:0] din,
    output [2:0] mod
);
  assign mod = (din % 14'd6);
endmodule
