module cell_e6ed94 (
    input [25:0] code_in,
    output [25:0] code_out
);
  assign code_out = {
    (^code_in[25:25]),
    (^code_in[25:24]),
    (^code_in[25:23]),
    (^code_in[25:22]),
    (^code_in[25:21]),
    (^code_in[25:20]),
    (^code_in[25:19]),
    (^code_in[25:18]),
    (^code_in[25:17]),
    (^code_in[25:16]),
    (^code_in[25:15]),
    (^code_in[25:14]),
    (^code_in[25:13]),
    (^code_in[25:12]),
    (^code_in[25:11]),
    (^code_in[25:10]),
    (^code_in[25:9]),
    (^code_in[25:8]),
    (^code_in[25:7]),
    (^code_in[25:6]),
    (^code_in[25:5]),
    (^code_in[25:4]),
    (^code_in[25:3]),
    (^code_in[25:2]),
    (^code_in[25:1]),
    (^code_in[25:0])
  };
endmodule
