module logic_d114a0 (
    input [10:0] din,
    output [14:0] enc
);
  assign enc = {
    (din[0]),
    (din[1]),
    (din[2]),
    (din[3]),
    (din[4]),
    (din[5]),
    (din[6]),
    (din[0] ^ din[1] ^ din[2] ^ din[3] ^ din[4] ^ din[5] ^ din[6]),
    (din[7]),
    (din[8]),
    (din[9]),
    (din[0] ^ din[1] ^ din[2] ^ din[3] ^ din[7] ^ din[8] ^ din[9]),
    (din[10]),
    (din[0] ^ din[1] ^ din[4] ^ din[5] ^ din[7] ^ din[8] ^ din[10]),
    (din[0] ^ din[2] ^ din[4] ^ din[6] ^ din[7] ^ din[9] ^ din[10])
  };
endmodule
