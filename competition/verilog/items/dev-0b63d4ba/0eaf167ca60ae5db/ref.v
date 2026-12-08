module cell_e51f97 (
    input [9:0] a,
    output [9:0] y
);
  assign y = {
    (a[9]),
    (a[8] ^ a[9]),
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
