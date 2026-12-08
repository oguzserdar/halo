module core_f2b933 (
    input [8:0] a,
    output [8:0] y
);
  assign y = {
    (a[8]),
    (a[7] ^ a[8]),
    (a[6] ^ a[7]),
    (a[5] ^ a[6]),
    (a[4] ^ a[5]),
    (a[3] ^ a[4]),
    (a[2] ^ a[3]),
    (a[1] ^ a[2]),
    (a[0] ^ a[1])
  };
endmodule
