module core_b6732f (
    input [7:0] din,
    output [7:0] dout
);
  assign dout = {
    (^din[7:7]),
    (^din[7:6]),
    (^din[7:5]),
    (^din[7:4]),
    (^din[7:3]),
    (^din[7:2]),
    (^din[7:1]),
    (^din[7:0])
  };
endmodule
