module path_995298 (
    input [16:0] code_in,
    output [16:0] code_out
);
  assign code_out = {
    (^code_in[16:16]),
    (^code_in[16:15]),
    (^code_in[16:14]),
    (^code_in[16:13]),
    (^code_in[16:12]),
    (^code_in[16:11]),
    (^code_in[16:10]),
    (^code_in[16:9]),
    (^code_in[16:8]),
    (^code_in[16:7]),
    (^code_in[16:6]),
    (^code_in[16:5]),
    (^code_in[16:4]),
    (^code_in[16:3]),
    (^code_in[16:2]),
    (^code_in[16:1]),
    (^code_in[16:0])
  };
endmodule
