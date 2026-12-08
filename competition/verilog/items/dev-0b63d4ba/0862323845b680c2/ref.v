module path_71a35d (
    input [15:0] din,
    output [15:0] dout
);
  assign dout = {
    (^din[15:15]),
    (^din[15:14]),
    (^din[15:13]),
    (^din[15:12]),
    (^din[15:11]),
    (^din[15:10]),
    (^din[15:9]),
    (^din[15:8]),
    (^din[15:7]),
    (^din[15:6]),
    (^din[15:5]),
    (^din[15:4]),
    (^din[15:3]),
    (^din[15:2]),
    (^din[15:1]),
    (^din[15:0])
  };
endmodule
