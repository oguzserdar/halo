module path_1c552f (
    input [9:0] a,
    output [9:0] y
);
  assign y = {
    (^a[9:9]),
    (^a[9:8]),
    (^a[9:7]),
    (^a[9:6]),
    (^a[9:5]),
    (^a[9:4]),
    (^a[9:3]),
    (^a[9:2]),
    (^a[9:1]),
    (^a[9:0])
  };
endmodule
