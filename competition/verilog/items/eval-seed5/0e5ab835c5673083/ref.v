module unit_b9ccd0 (
    input [22:0] din,
    output [22:0] dout
);
  assign dout = {
    (din[22]),
    (din[21] ^ din[22]),
    (din[20] ^ din[21]),
    (din[19] ^ din[20]),
    (din[18] ^ din[19]),
    (din[17] ^ din[18]),
    (din[16] ^ din[17]),
    (din[15] ^ din[16]),
    (din[14] ^ din[15]),
    (din[13] ^ din[14]),
    (din[12] ^ din[13]),
    (din[11] ^ din[12]),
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
