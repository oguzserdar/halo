module block_d087da (
    input [10:0] msg,
    output [15:0] word
);
  assign word = {
    (msg[10]),
    (msg[9]),
    (msg[8]),
    (msg[7]),
    (msg[6]),
    (msg[5]),
    (msg[4]),
    (msg[4] ^ msg[5] ^ msg[6] ^ msg[7] ^ msg[8] ^ msg[9] ^ msg[10]),
    (msg[3]),
    (msg[2]),
    (msg[1]),
    (msg[1] ^ msg[2] ^ msg[3] ^ msg[7] ^ msg[8] ^ msg[9] ^ msg[10]),
    (msg[0]),
    (msg[0] ^ msg[2] ^ msg[3] ^ msg[5] ^ msg[6] ^ msg[9] ^ msg[10]),
    (msg[0] ^ msg[1] ^ msg[3] ^ msg[4] ^ msg[6] ^ msg[8] ^ msg[10]),
    (msg[0] ^ msg[1] ^ msg[2] ^ msg[4] ^ msg[5] ^ msg[7] ^ msg[10])
  };
endmodule
