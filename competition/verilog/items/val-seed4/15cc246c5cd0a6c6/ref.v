module core_354068 (
    input [7:0] din,
    output [3:0] mod
);
  assign mod = (din % 8'd15);
endmodule
