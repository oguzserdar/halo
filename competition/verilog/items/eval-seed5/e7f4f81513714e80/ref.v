module unit_52dda6 (
    input [23:0] code_in,
    output [23:0] code_out
);
  assign code_out = {
    (^code_in[23:23]),
    (^code_in[23:22]),
    (^code_in[23:21]),
    (^code_in[23:20]),
    (^code_in[23:19]),
    (^code_in[23:18]),
    (^code_in[23:17]),
    (^code_in[23:16]),
    (^code_in[23:15]),
    (^code_in[23:14]),
    (^code_in[23:13]),
    (^code_in[23:12]),
    (^code_in[23:11]),
    (^code_in[23:10]),
    (^code_in[23:9]),
    (^code_in[23:8]),
    (^code_in[23:7]),
    (^code_in[23:6]),
    (^code_in[23:5]),
    (^code_in[23:4]),
    (^code_in[23:3]),
    (^code_in[23:2]),
    (^code_in[23:1]),
    (^code_in[23:0])
  };
endmodule
