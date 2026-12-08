module path_3ac040 (
    input [11:0] din,
    output [11:0] dout
);
  assign dout = {
    (din[11]),
    (din[10] ^ din[11]),
    (din[9] ^ din[10]),
    (din[8] ^ din[9]),
    (din[7] ^ din[8]),
    (din[6] ^ din[7]),
    (din[5] ^ din[6]),
    (din[4] ^ din[5]),
    (din[3] ^ din[4]),
    (din[2] ^ din[3]),
    (din[1] ^ din[2]),
    (din[0] ^ din[1])
  };
endmodule
