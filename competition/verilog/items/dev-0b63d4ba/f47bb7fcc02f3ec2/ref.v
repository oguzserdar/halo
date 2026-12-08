module logic_613b4a (
    input [24:0] din,
    output [24:0] dout
);
  assign dout = {
    (^din[24:24]),
    (^din[24:23]),
    (^din[24:22]),
    (^din[24:21]),
    (^din[24:20]),
    (^din[24:19]),
    (^din[24:18]),
    (^din[24:17]),
    (^din[24:16]),
    (^din[24:15]),
    (^din[24:14]),
    (^din[24:13]),
    (^din[24:12]),
    (^din[24:11]),
    (^din[24:10]),
    (^din[24:9]),
    (^din[24:8]),
    (^din[24:7]),
    (^din[24:6]),
    (^din[24:5]),
    (^din[24:4]),
    (^din[24:3]),
    (^din[24:2]),
    (^din[24:1]),
    (^din[24:0])
  };
endmodule
