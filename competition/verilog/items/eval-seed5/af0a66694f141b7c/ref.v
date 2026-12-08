module block_f04feb (
    input [25:0] din,
    output [30:0] enc
);
  assign enc = {
    (din[0] ^ din[2] ^ din[4] ^ din[6] ^ din[8] ^ din[10] ^ din[12] ^ din[14] ^ din[15] ^ din[17] ^ din[19] ^ din[21] ^ din[22] ^ din[24] ^ din[25]),
    (din[0] ^ din[1] ^ din[4] ^ din[5] ^ din[8] ^ din[9] ^ din[12] ^ din[13] ^ din[15] ^ din[16] ^ din[19] ^ din[20] ^ din[22] ^ din[23] ^ din[25]),
    (din[25]),
    (din[0] ^ din[1] ^ din[2] ^ din[3] ^ din[8] ^ din[9] ^ din[10] ^ din[11] ^ din[15] ^ din[16] ^ din[17] ^ din[18] ^ din[22] ^ din[23] ^ din[24]),
    (din[24]),
    (din[23]),
    (din[22]),
    (din[0] ^ din[1] ^ din[2] ^ din[3] ^ din[4] ^ din[5] ^ din[6] ^ din[7] ^ din[15] ^ din[16] ^ din[17] ^ din[18] ^ din[19] ^ din[20] ^ din[21]),
    (din[21]),
    (din[20]),
    (din[19]),
    (din[18]),
    (din[17]),
    (din[16]),
    (din[15]),
    (din[0] ^ din[1] ^ din[2] ^ din[3] ^ din[4] ^ din[5] ^ din[6] ^ din[7] ^ din[8] ^ din[9] ^ din[10] ^ din[11] ^ din[12] ^ din[13] ^ din[14]),
    (din[14]),
    (din[13]),
    (din[12]),
    (din[11]),
    (din[10]),
    (din[9]),
    (din[8]),
    (din[7]),
    (din[6]),
    (din[5]),
    (din[4]),
    (din[3]),
    (din[2]),
    (din[1]),
    (din[0])
  };
endmodule
