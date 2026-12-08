module unit_77b9a2 (
    input [14:0] rx,
    output [10:0] d,
    output corr
);
  wire [3:0] s;
  assign s[0] = rx[14] ^ rx[12] ^ rx[10] ^ rx[8] ^ rx[6] ^ rx[4] ^ rx[2] ^ rx[0];
  assign s[1] = rx[13] ^ rx[12] ^ rx[9] ^ rx[8] ^ rx[5] ^ rx[4] ^ rx[1] ^ rx[0];
  assign s[2] = rx[11] ^ rx[10] ^ rx[9] ^ rx[8] ^ rx[3] ^ rx[2] ^ rx[1] ^ rx[0];
  assign s[3] = rx[7] ^ rx[6] ^ rx[5] ^ rx[4] ^ rx[3] ^ rx[2] ^ rx[1] ^ rx[0];
  assign d = {
    (rx[0] ^ (s == 4'd15)),
    (rx[1] ^ (s == 4'd14)),
    (rx[2] ^ (s == 4'd13)),
    (rx[3] ^ (s == 4'd12)),
    (rx[4] ^ (s == 4'd11)),
    (rx[5] ^ (s == 4'd10)),
    (rx[6] ^ (s == 4'd9)),
    (rx[8] ^ (s == 4'd7)),
    (rx[9] ^ (s == 4'd6)),
    (rx[10] ^ (s == 4'd5)),
    (rx[12] ^ (s == 4'd3))
  };
  assign corr = |s;
endmodule
