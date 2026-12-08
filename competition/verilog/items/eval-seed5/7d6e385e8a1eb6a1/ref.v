module engine_e76c4b (
    input [28:0] code_in,
    output [28:0] code_out
);
  assign code_out = {
    (^code_in[28:28]),
    (^code_in[28:27]),
    (^code_in[28:26]),
    (^code_in[28:25]),
    (^code_in[28:24]),
    (^code_in[28:23]),
    (^code_in[28:22]),
    (^code_in[28:21]),
    (^code_in[28:20]),
    (^code_in[28:19]),
    (^code_in[28:18]),
    (^code_in[28:17]),
    (^code_in[28:16]),
    (^code_in[28:15]),
    (^code_in[28:14]),
    (^code_in[28:13]),
    (^code_in[28:12]),
    (^code_in[28:11]),
    (^code_in[28:10]),
    (^code_in[28:9]),
    (^code_in[28:8]),
    (^code_in[28:7]),
    (^code_in[28:6]),
    (^code_in[28:5]),
    (^code_in[28:4]),
    (^code_in[28:3]),
    (^code_in[28:2]),
    (^code_in[28:1]),
    (^code_in[28:0])
  };
endmodule
