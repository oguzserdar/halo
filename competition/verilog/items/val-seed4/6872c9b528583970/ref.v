module core_04eee8 (
    input [11:0] din,
    output [3:0] mod
);
  assign mod = (din % 12'd14);
endmodule
