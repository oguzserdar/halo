module block_484271 (
    input [3:0] msg,
    output [7:0] word
);
  assign word = {
    (msg[0]),
    (msg[1]),
    (msg[2]),
    (msg[0] ^ msg[1] ^ msg[2]),
    (msg[3]),
    (msg[0] ^ msg[1] ^ msg[3]),
    (msg[0] ^ msg[2] ^ msg[3]),
    (msg[1] ^ msg[2] ^ msg[3])
  };
endmodule
