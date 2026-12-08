module path_954816 (
    input [14:0] rx,
    output [10:0] d,
    output corr
);
  wire [3:0] s;
  assign s[0] = rx[0] ^ rx[2] ^ rx[4] ^ rx[6] ^ rx[8] ^ rx[10] ^ rx[12] ^ rx[14];
  assign s[1] = rx[1] ^ rx[2] ^ rx[5] ^ rx[6] ^ rx[9] ^ rx[10] ^ rx[13] ^ rx[14];
  assign s[2] = rx[3] ^ rx[4] ^ rx[5] ^ rx[6] ^ rx[11] ^ rx[12] ^ rx[13] ^ rx[14];
  assign s[3] = rx[7] ^ rx[8] ^ rx[9] ^ rx[10] ^ rx[11] ^ rx[12] ^ rx[13] ^ rx[14];
  assign d = {
    (rx[2] ^ (s == 4'd3)),
    (rx[4] ^ (s == 4'd5)),
    (rx[5] ^ (s == 4'd6)),
    (rx[6] ^ (s == 4'd7)),
    (rx[8] ^ (s == 4'd9)),
    (rx[9] ^ (s == 4'd10)),
    (rx[10] ^ (s == 4'd11)),
    (rx[11] ^ (s == 4'd12)),
    (rx[12] ^ (s == 4'd13)),
    (rx[13] ^ (s == 4'd14)),
    (rx[14] ^ (s == 4'd15))
  };
  assign corr = |s;
endmodule
