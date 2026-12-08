module engine_fd402a (
    input [13:0] din,
    output [13:0] dout
);
  assign dout = {
    (^din[13:13]),
    (^din[13:12]),
    (^din[13:11]),
    (^din[13:10]),
    (^din[13:9]),
    (^din[13:8]),
    (^din[13:7]),
    (^din[13:6]),
    (^din[13:5]),
    (^din[13:4]),
    (^din[13:3]),
    (^din[13:2]),
    (^din[13:1]),
    (^din[13:0])
  };
endmodule
