module path_dd7121 (
    input [10:0] din,
    output [10:0] dout
);
  assign dout = {
    (din[10]),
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
